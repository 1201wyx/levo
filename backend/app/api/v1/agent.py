import os
import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Any

import requests
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select

from app.api.v1.endpoints import get_current_user
from app.api.v1.endpoints import _validate_structured_lyrics
from app.core.config import settings
from app.db.database import SessionLocal
from app.models.models import AgentChatMessage, AgentChatSession, User
from app.services.levo_formatter import process_to_levo_format
from app.services.llm_client import LLMClient


router = APIRouter()

AUTO_PROMPT_TYPES = {
    "Auto",
    "Pop",
    "Latin",
    "Rock",
    "Electronic",
    "Metal",
    "Country",
    "R&B/Soul",
    "Ballad",
    "Jazz",
    "World",
    "Hip-Hop",
    "Funk",
    "Soundtrack",
}

_VOCAB_CACHE: dict[str, list[str]] = {}
_SAMPLE_CACHE: list[dict[str, str]] = []

AGENT_MAX_RETRIES = int(os.getenv("AGENT_MAX_RETRIES", "3"))
AGENT_REQUIRE_CHINESE = os.getenv("AGENT_REQUIRE_CHINESE", "0").strip().lower() in {"1", "true", "yes", "on"}
AGENT_DESCRIPTIONS_MODE = (os.getenv("AGENT_DESCRIPTIONS_MODE", "free") or "free").strip().lower()
AGENT_FEWSHOT_K = int(os.getenv("AGENT_FEWSHOT_K", "2"))
LYRICS_VALIDATION_MODE = (os.getenv("LYRICS_VALIDATION_MODE", "strict") or "strict").strip().lower()
LYRICS_REQUIRE_VERSE_CHORUS = os.getenv("LYRICS_REQUIRE_VERSE_CHORUS", "1").strip().lower() not in {"0", "false", "no", "off"}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _read_lines(p: Path) -> list[str]:
    try:
        raw = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    out: list[str] = []
    for line in raw:
        s = line.strip()
        if not s:
            continue
        out.append(s)
    return out


def _load_vocab() -> dict[str, list[str]]:
    if _VOCAB_CACHE:
        return _VOCAB_CACHE
    base = _project_root() / "levo_debug_ft"
    _VOCAB_CACHE["genre"] = _read_lines(base / "genre.txt")
    _VOCAB_CACHE["instrument"] = _read_lines(base / "instrument.txt")
    _VOCAB_CACHE["emotion"] = _read_lines(base / "emotion.txt")
    _VOCAB_CACHE["gender"] = _read_lines(base / "gender.txt")
    return _VOCAB_CACHE


def _load_samples(limit: int = 200) -> list[dict[str, str]]:
    global _SAMPLE_CACHE
    if _SAMPLE_CACHE:
        return _SAMPLE_CACHE
    p = _project_root() / "levo_debug_ft" / "test100_v2_sg_des.jsonl"
    if not p.exists():
        _SAMPLE_CACHE = []
        return _SAMPLE_CACHE
    items: list[dict[str, str]] = []
    try:
        with p.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if len(items) >= limit:
                    break
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except Exception:
                    continue
                desc = str(obj.get("descriptions") or "").strip()
                lyr = str(obj.get("gt_lyric") or "").strip()
                if desc and lyr:
                    items.append({"descriptions": desc, "gt_lyric": lyr})
    except Exception:
        items = []
    _SAMPLE_CACHE = items
    return _SAMPLE_CACHE


def _tokenize(text: str) -> set[str]:
    if not text:
        return set()
    t = text.lower()
    tokens = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", t)
    return {x for x in tokens if x}


def _score_overlap(a: set[str], b: set[str]) -> int:
    if not a or not b:
        return 0
    return len(a & b)


def _is_mostly_chinese(text: str) -> bool:
    if not text:
        return False
    s = text
    chinese = len(re.findall(r"[\u4e00-\u9fff]", s))
    total = len(re.findall(r"[a-zA-Z\u4e00-\u9fff]", s))
    if total <= 0:
        return False
    return (chinese / total) >= 0.2


def _normalize_auto_type(v: str) -> str:
    s = (v or "").strip()
    if not s:
        return "Auto"
    if s in AUTO_PROMPT_TYPES:
        return s
    s2 = s.replace(" ", "")
    if s2 in AUTO_PROMPT_TYPES:
        return s2
    low = s.lower()
    if "rock" in low or "摇滚" in s:
        return "Rock"
    if "metal" in low or "金属" in s:
        return "Metal"
    if "electronic" in low or "edm" in low or "电子" in s:
        return "Electronic"
    if "hip-hop" in low or "hiphop" in low or "嘻哈" in s:
        return "Hip-Hop"
    if "jazz" in low or "爵士" in s:
        return "Jazz"
    if "latin" in low or "拉丁" in s:
        return "Latin"
    if "country" in low or "乡村" in s:
        return "Country"
    if "funk" in low or "放克" in s:
        return "Funk"
    if "soundtrack" in low or "配乐" in s or "影视" in s:
        return "Soundtrack"
    if "ballad" in low or "抒情" in s:
        return "Ballad"
    if "pop" in low or "流行" in s:
        return "Pop"
    return "Auto"


def _build_vocab_hints(user_text: str, k: int = 14) -> dict[str, list[str]]:
    vocab = _load_vocab()
    u = (user_text or "").lower()
    hints: dict[str, list[str]] = {"gender": ["male", "female", "mixed"]}

    def pick(pool: list[str], prefer: list[str], fallback: list[str]) -> list[str]:
        chosen: list[str] = []
        for p in prefer:
            for item in pool:
                if item.lower() == p.lower() and item not in chosen:
                    chosen.append(item)
        for item in pool:
            if len(chosen) >= k:
                break
            low = item.lower()
            if any(x in low for x in prefer) and item not in chosen:
                chosen.append(item)
        for item in pool:
            if len(chosen) >= k:
                break
            if item in chosen:
                continue
            if any(x in u for x in item.lower().split()):
                chosen.append(item)
        for item in fallback:
            if len(chosen) >= k:
                break
            for v in pool:
                if v.lower() == item.lower() and v not in chosen:
                    chosen.append(v)
        if not chosen:
            chosen = pool[:k]
        return chosen[:k]

    if "摇滚" in user_text or "rock" in u:
        hints["genre"] = pick(vocab.get("genre", []), ["rock", "arena rock", "hard rock", "pop rock"], ["rock", "arena rock"])
        hints["emotion"] = pick(vocab.get("emotion", []), ["energetic", "anthemic", "driving", "triumphant"], ["energetic", "anthemic"])
        hints["instrument"] = pick(
            vocab.get("instrument", []),
            ["electric guitar", "bass guitar", "drum kit", "drums", "backing vocals"],
            ["electric guitar", "bass guitar", "drum kit", "backing vocals"],
        )
        return hints
    if "电子" in user_text or "electronic" in u or "edm" in u:
        hints["genre"] = pick(vocab.get("genre", []), ["electronic", "edm", "house", "trance"], ["electronic", "edm"])
        hints["emotion"] = pick(vocab.get("emotion", []), ["danceable", "euphoric", "groovy", "energetic"], ["danceable", "euphoric"])
        hints["instrument"] = pick(vocab.get("instrument", []), ["synthesizer", "drum machine", "synth bass", "sampler"], ["synthesizer", "drum machine", "synth bass"])
        return hints
    if "国风" in user_text or "中国风" in user_text or "gufeng" in u or "guofeng" in u:
        hints["genre"] = pick(vocab.get("genre", []), ["guofeng", "gufeng", "chinese traditional", "chinese folk"], ["guofeng", "chinese traditional"])
        hints["emotion"] = pick(vocab.get("emotion", []), ["nostalgic", "tender", "wistful", "reflective"], ["nostalgic", "tender"])
        hints["instrument"] = pick(vocab.get("instrument", []), ["guzheng", "erhu", "dizi", "pipa"], ["guzheng", "erhu", "dizi"])
        return hints

    hints["genre"] = vocab.get("genre", [])[:k]
    hints["emotion"] = vocab.get("emotion", [])[:k]
    hints["instrument"] = vocab.get("instrument", [])[:k]
    return hints


def _select_training_examples(user_text: str, k: int = 2) -> list[dict[str, str]]:
    samples = _load_samples()
    if not samples:
        return []
    ut = _tokenize(user_text)
    scored: list[tuple[int, dict[str, str]]] = []
    for it in samples:
        score = _score_overlap(ut, _tokenize(it.get("descriptions", "")))
        if score <= 0:
            continue
        scored.append((score, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = [x[1] for x in scored[:k]]
    if picked:
        return picked
    return samples[:k]


def _normalize_descriptions(desc: str, user_text: str, auto_type: str) -> str:
    vocab = _load_vocab()
    allowed_genre = {x.lower(): x for x in vocab.get("genre", [])}
    allowed_emotion = {x.lower(): x for x in vocab.get("emotion", [])}
    allowed_instrument = {x.lower(): x for x in vocab.get("instrument", [])}
    allowed_gender = {x.lower(): x for x in vocab.get("gender", [])}

    raw = re.split(r"[,，;；\n]+", desc or "")
    tokens = [x.strip() for x in raw if x.strip()]
    genres: list[str] = []
    emotions: list[str] = []
    instruments: list[str] = []
    genders: list[str] = []

    for t in tokens:
        low = t.lower()
        if low in allowed_genre and allowed_genre[low] not in genres:
            genres.append(allowed_genre[low])
            continue
        if low in allowed_emotion and allowed_emotion[low] not in emotions:
            emotions.append(allowed_emotion[low])
            continue
        if low in allowed_instrument and allowed_instrument[low] not in instruments:
            instruments.append(allowed_instrument[low])
            continue
        if low in allowed_gender and allowed_gender[low] not in genders:
            genders.append(allowed_gender[low])
            continue

    u = (user_text or "").lower()
    if not genres:
        if auto_type == "Rock" and "rock" in allowed_genre:
            genres.append(allowed_genre["rock"])
        elif auto_type == "Electronic" and "electronic" in allowed_genre:
            genres.append(allowed_genre["electronic"])
        elif auto_type == "Metal" and "metalcore" in allowed_genre:
            genres.append(allowed_genre["metalcore"])
        elif "guofeng" in allowed_genre and ("国风" in user_text or "guofeng" in u):
            genres.append(allowed_genre["guofeng"])
        else:
            genres = vocab.get("genre", [])[:1]

    if not emotions:
        if "energetic" in allowed_emotion and (auto_type in {"Rock", "Electronic", "Metal"}):
            emotions.append(allowed_emotion["energetic"])
        else:
            emotions = vocab.get("emotion", [])[:1]

    if len(instruments) < 3:
        base = []
        if auto_type == "Rock":
            base = ["electric guitar", "bass guitar", "drum kit", "backing vocals"]
        elif auto_type == "Electronic":
            base = ["synthesizer", "drum machine", "synth bass", "sampler"]
        elif auto_type == "Metal":
            base = ["electric guitar", "bass guitar", "drum kit", "sound effects"]
        else:
            base = ["piano", "drum kit", "bass"]
        for b in base:
            if b in allowed_instrument and allowed_instrument[b] not in instruments:
                instruments.append(allowed_instrument[b])
            if len(instruments) >= 5:
                break

    out: list[str] = []
    out.extend(genres[:2])
    out.extend(emotions[:2])
    out.extend(instruments[:6])
    if genders:
        out.insert(0, genders[0])
    return ", ".join(out)


def _should_require_chinese(user_text: str) -> bool:
    if AGENT_REQUIRE_CHINESE:
        return True
    return _is_mostly_chinese(user_text)


def _session_id_norm(s: Optional[str]) -> str:
    sid = (s or "").strip()
    if not sid:
        return "default"
    return "".join(ch for ch in sid if ch.isalnum() or ch in {"-", "_"})[:64] or "default"


def _session_prefix(session_id: str) -> str:
    return f"__sid:{session_id}__\n"


def _split_session_content(content: str) -> tuple[str, str]:
    s = str(content or "")
    if s.startswith("__sid:"):
        head, _, rest = s.partition("\n")
        if head.startswith("__sid:") and head.endswith("__"):
            sid = head[len("__sid:") : -len("__")]
            sid = _session_id_norm(sid)
            return sid, rest
    return "default", s


def _with_session(content: str, session_id: str) -> str:
    sid = _session_id_norm(session_id)
    if sid == "default":
        return content
    return _session_prefix(sid) + (content or "")


class ChatMessage(BaseModel):
    role: str
    content: str


class AgentChatRequest(BaseModel):
    message: Optional[str] = None
    messages: Optional[list[ChatMessage]] = None
    style: Optional[str] = None
    session_id: Optional[str] = None
    output_mode: Optional[str] = None


class AgentChatResponse(BaseModel):
    reply: str
    selected_style: Optional[str] = None
    suggested_prompt: Optional[str] = None
    suggested_descriptions: Optional[str] = None
    suggested_auto_prompt_audio_type: Optional[str] = None
    song_json: Optional[dict[str, Any]] = None


class AgentSessionItem(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class AgentSessionsResponse(BaseModel):
    items: list[AgentSessionItem]


class AgentSessionCreateRequest(BaseModel):
    title: Optional[str] = None


class AgentSessionUpdateRequest(BaseModel):
    title: Optional[str] = None

class AgentStatusResponse(BaseModel):
    configured: bool
    base_url: str
    model: str
    reachable: bool


class AgentHistoryItem(BaseModel):
    role: str
    content: str
    created_at: str


class AgentHistoryResponse(BaseModel):
    items: list[AgentHistoryItem]


def _detect_style(text: str) -> Optional[str]:
    t = (text or "").lower()
    if "摇滚" in text or "rock" in t:
        return "摇滚"
    if "中国风" in text or "国风" in text or "chinese" in t:
        return "中国风"
    if "电子" in text or "electronic" in t or "edm" in t:
        return "电子"
    if "古典" in text or "classical" in t:
        return "古典"
    return None


def _extract_last_json_line(text: str) -> Optional[str]:
    if not text:
        return None
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            return s
    return None


def _extract_json_object(text: str) -> Optional[dict[str, Any]]:
    if not text:
        return None
    s = str(text).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        obj = json.loads(s[start : end + 1])
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


class SongJsonPayload(BaseModel):
    title: Optional[str] = None
    language: Optional[str] = None
    auto_prompt_audio_type: Optional[str] = None
    descriptions: str
    lyrics_paragraphs: list[str]


def _fallback_compose(user_text: str, style_hint: Optional[str]) -> tuple[str, str, str]:
    t = (user_text or "").lower()
    auto_type = "Auto"
    if "摇滚" in user_text or "rock" in t:
        auto_type = "Rock"
    elif "金属" in user_text or "metal" in t:
        auto_type = "Metal"
    elif "电子" in user_text or "edm" in t or "electronic" in t:
        auto_type = "Electronic"
    elif "嘻哈" in user_text or "hip-hop" in t:
        auto_type = "Hip-Hop"
    elif "爵士" in user_text or "jazz" in t:
        auto_type = "Jazz"
    elif "拉丁" in user_text or "latin" in t:
        auto_type = "Latin"
    elif "乡村" in user_text or "country" in t:
        auto_type = "Country"
    elif "放克" in user_text or "funk" in t:
        auto_type = "Funk"
    elif "影视" in user_text or "配乐" in user_text or "soundtrack" in t:
        auto_type = "Soundtrack"
    elif "抒情" in user_text or "ballad" in t:
        auto_type = "Ballad"
    elif "流行" in user_text or "pop" in t:
        auto_type = "Pop"

    descriptions = ""
    if auto_type == "Rock" and ("篮球" in user_text or "运动" in user_text or "比赛" in user_text):
        descriptions = "竞技场摇滚, 体育颂歌, 140bpm, 失真电吉他, 强劲鼓组, 贝斯推进, 万人合唱"
        lyrics = (
            "[intro-medium]; "
            "[verse] 地板的纹路记下每次呼吸. 汗水落下像鼓点敲击. 眼神交汇战术更清晰.; "
            "[pre-chorus] 时间绷到极限. 防守贴身不留空隙. 心跳别停在半途.; "
            "[chorus] 燃烧吧硬木上的火焰! 把呐喊砸向篮筐尽端! 不退缩不服输我们向前!; "
            "[bridge] 暂停里深呼吸. 抬头看那道光. 把疲惫重置成锋芒.; "
            "[final-chorus] 更猛烈的合唱. 最后一击定胜负. 把胜利唱到天亮!; "
            "[outro-medium]"
        )
        return lyrics, descriptions, auto_type

    if not descriptions:
        if auto_type == "Rock":
            descriptions = "摇滚, 失真电吉他, 强劲鼓组, 贝斯推进, 高能量"
        elif auto_type == "Metal":
            descriptions = "金属, 重鼓, 高增益吉他, 快速节奏, 攻击性"
        elif auto_type == "Electronic":
            descriptions = "电子, 合成器, 强律动, 脉冲低频, 空间感"
        elif auto_type == "Soundtrack":
            descriptions = "影视配乐, 史诗感, 层次推进, 管弦/合成铺底, 氛围张力"
        else:
            descriptions = "节奏清晰, 主歌副歌结构, 旋律上口, 情绪推进"

    lyrics = (
        "[intro-medium]; "
        "[verse] 夜色把脚步压得更紧. 心跳跟着鼓点往前冲. 眼神交汇不需要解释.; "
        "[pre-chorus] 时间在胸口拉长. 呼吸贴着节拍不退让.; "
        "[chorus] 现在就点燃这团火! 把犹豫都丢在身后! 我们要更高更快更强!; "
        "[bridge] 短暂的安静像深呼吸. 把信念重新握紧.; "
        "[final-chorus] 更猛烈的呐喊更坚定. 把胜利唱到天亮!; "
        "[outro-medium]"
    )
    return lyrics, descriptions, auto_type


@router.post("/agent/chat", response_model=AgentChatResponse)
async def agent_chat(req: AgentChatRequest, current_user: User = Depends(get_current_user)):
    msg = (req.message or "").strip() if req.message is not None else ""
    incoming_messages = req.messages or []
    if not msg and not incoming_messages:
        raise HTTPException(status_code=400, detail="Empty message")
    session_id = _session_id_norm(req.session_id)

    selected_style = req.style.strip() if req.style else None
    if selected_style and selected_style.lower() == "auto":
        selected_style = None
    if not selected_style and msg:
        selected_style = _detect_style(msg)
    output_mode = (req.output_mode or "text").strip().lower()
    if output_mode not in {"text", "song_json"}:
        output_mode = "text"

    llm = LLMClient.from_env()
    reply = ""
    suggested_prompt = ""
    suggested_descriptions = ""
    suggested_auto_type = ""
    song_json: Optional[dict[str, Any]] = None

    if llm:
        require_verse_chorus = bool(LYRICS_REQUIRE_VERSE_CHORUS) and LYRICS_VALIDATION_MODE != "off"
        user_text = msg or (incoming_messages[-1].content if incoming_messages else "")
        auto_type = _normalize_auto_type((selected_style or "").strip() or _detect_style(user_text) or "")
        if not auto_type:
            auto_type = _normalize_auto_type(user_text)
        suggested_auto_type = auto_type or (selected_style or None) or "Auto"

        if output_mode == "song_json":
            song_json_system = (
                "你既是音乐创作助手，也是结构化输出器。"
                "你必须只输出一个 JSON 对象，不要输出任何额外文字，不要 markdown。"
                'JSON schema：{"title":string,"language":"zh"|"en","auto_prompt_audio_type":string,"descriptions":string,"lyrics_paragraphs":[string,string,string,string]}。'
                "约束：lyrics_paragraphs 必须正好 4 段；每段之间不要包含 '[' 或 ']' 或 ';'；不要包含 markdown。"
                f"auto_prompt_audio_type 必须从这些值中选一个：{sorted(list(AUTO_PROMPT_TYPES))}。"
                "descriptions 用英文逗号分隔，尽量像 prompt 关键词（例如 soft, melodic, dreamy）。"
            )
            model_messages: list[dict[str, Any]] = [{"role": "system", "content": song_json_system}]
            if incoming_messages:
                model_messages.extend([{"role": m.role, "content": m.content} for m in incoming_messages])
            else:
                model_messages.append({"role": "user", "content": msg})

            last_error = ""
            parsed: Optional[SongJsonPayload] = None
            parsed_obj: Optional[dict[str, Any]] = None
            for attempt in range(max(1, AGENT_MAX_RETRIES)):
                temperature = 0.4 if attempt == 0 else 0.2
                content = llm.chat_completions(messages=model_messages, temperature=temperature) or ""
                obj = _extract_json_object(content)
                if not isinstance(obj, dict):
                    last_error = "JSON 解析失败"
                    model_messages.append({"role": "system", "content": song_json_system})
                    model_messages.append({"role": "user", "content": f"上一次{last_error}。请只输出一个 JSON 对象。"})
                    continue
                try:
                    parsed = SongJsonPayload.model_validate(obj)
                    parsed_obj = obj
                except Exception:
                    parsed = None
                    parsed_obj = None
                    last_error = "JSON 字段不符合 schema"
                    model_messages.append({"role": "system", "content": song_json_system})
                    model_messages.append({"role": "user", "content": f"上一次{last_error}。请按 schema 输出。"})
                    continue

                if len(parsed.lyrics_paragraphs or []) != 4:
                    last_error = "lyrics_paragraphs 数量不为 4"
                    parsed = None
                    parsed_obj = None
                    model_messages.append({"role": "system", "content": song_json_system})
                    model_messages.append({"role": "user", "content": f"上一次{last_error}。必须正好 4 段。"})
                    continue
                bad = False
                for p in parsed.lyrics_paragraphs:
                    if any(x in (p or "") for x in ["[", "]", ";", "```", "**", "###"]):
                        bad = True
                        break
                if bad:
                    last_error = "歌词包含了结构符号/markdown"
                    parsed = None
                    parsed_obj = None
                    model_messages.append({"role": "system", "content": song_json_system})
                    model_messages.append({"role": "user", "content": f"上一次{last_error}。请清理后重新输出 JSON。"})
                    continue

                break

            if parsed:
                song_json = parsed_obj or {
                    "title": parsed.title,
                    "language": parsed.language,
                    "auto_prompt_audio_type": parsed.auto_prompt_audio_type,
                    "descriptions": parsed.descriptions,
                    "lyrics_paragraphs": parsed.lyrics_paragraphs,
                }
                auto_t = _normalize_auto_type(parsed.auto_prompt_audio_type or suggested_auto_type)
                suggested_auto_type = auto_t or suggested_auto_type or "Auto"
                suggested_descriptions = _normalize_descriptions(str(parsed.descriptions or "").strip(), user_text, suggested_auto_type)
                raw_lyrics = "\n\n".join([str(x or "").strip() for x in (parsed.lyrics_paragraphs or []) if str(x or "").strip()])
                is_chinese = _should_require_chinese(user_text)
                formatted = process_to_levo_format(raw_lyrics, is_chinese=is_chinese)
                try:
                    formatted = _validate_structured_lyrics(formatted, require_verse_chorus=require_verse_chorus)
                except Exception:
                    formatted = process_to_levo_format(raw_lyrics, is_chinese=is_chinese)
                suggested_prompt = formatted
                reply = (
                    "已生成歌曲 JSON，并在后端把 4 段歌词自动套入 LeVo 结构标签与标点规则。\n"
                    f"auto_prompt_audio_type: {suggested_auto_type}\n"
                    f"descriptions: {suggested_descriptions}"
                )
            else:
                lyrics, desc, auto_type = _fallback_compose(user_text, selected_style)
                suggested_prompt = lyrics
                suggested_descriptions = desc
                suggested_auto_type = auto_type
                reply = "歌曲 JSON 生成失败，已回退为模板输出。"
        else:
            raw_lyrics_system = (
                "你只负责写歌词内容本身，不要输出任何结构标签。"
                "请根据用户主题写 4 段歌词，每段之间用一个空行分隔。"
                "禁止输出 '[' 或 ']' 或 ';' 或 markdown。"
                "只输出歌词正文，不要解释。"
            )
            model_messages: list[dict[str, Any]] = [{"role": "system", "content": raw_lyrics_system}]
            if incoming_messages:
                model_messages.extend([{"role": m.role, "content": m.content} for m in incoming_messages])
            else:
                model_messages.append({"role": "user", "content": msg})

            last_error = ""
            raw_lyrics = ""
            for attempt in range(max(1, AGENT_MAX_RETRIES)):
                temperature = 0.7 if attempt == 0 else 0.3
                content = llm.chat_completions(messages=model_messages, temperature=temperature) or ""
                raw_lyrics = (content or "").strip()
                if not raw_lyrics:
                    last_error = "输出为空"
                    model_messages.append({"role": "system", "content": raw_lyrics_system})
                    model_messages.append({"role": "user", "content": f"上一次{last_error}。请重写，只输出歌词正文。"})
                    continue
                if any(x in raw_lyrics for x in ["[", "]", ";", "```", "**", "###"]):
                    last_error = "包含了结构标签/分号/markdown"
                    model_messages.append({"role": "system", "content": raw_lyrics_system})
                    model_messages.append({"role": "user", "content": f"上一次{last_error}。请删除这些符号，只输出 4 段纯文本歌词，每段之间空行。"})
                    continue
                break

            is_chinese = _should_require_chinese(user_text)
            formatted = process_to_levo_format(raw_lyrics, is_chinese=is_chinese)
            try:
                formatted = _validate_structured_lyrics(formatted, require_verse_chorus=require_verse_chorus)
            except Exception:
                formatted = process_to_levo_format(raw_lyrics, is_chinese=is_chinese)

            suggested_prompt = formatted
            suggested_descriptions = _normalize_descriptions("", user_text, suggested_auto_type)
            reply = (
                "已生成 4 段纯文本歌词，并在后端自动套入 LeVo 结构标签与标点规则。\n"
                f"auto_prompt_audio_type: {suggested_auto_type}\n"
                f"descriptions: {suggested_descriptions}"
            )

        if not suggested_prompt:
            lyrics, desc, auto_type = _fallback_compose(msg or (incoming_messages[-1].content if incoming_messages else ""), selected_style)
            suggested_prompt = lyrics
            suggested_descriptions = desc
            suggested_auto_type = auto_type
            selected_style = auto_type or selected_style
    else:
        reply = "已收到问题。当前智能体模型未配置，请检查 LLM_BASE_URL/LLM_MODEL。"

    db = SessionLocal()
    try:
        if session_id == "default":
            exists = db.query(AgentChatSession).filter(AgentChatSession.user_id == int(current_user.id)).filter(AgentChatSession.id == "default").first()
            if not exists:
                db.add(AgentChatSession(id="default", user_id=int(current_user.id), title="默认对话"))
                db.commit()
        else:
            exists = db.query(AgentChatSession).filter(AgentChatSession.user_id == int(current_user.id)).filter(AgentChatSession.id == session_id).first()
            if not exists:
                db.add(AgentChatSession(id=session_id, user_id=int(current_user.id), title="新对话"))
                db.commit()

        user_msg = msg or (incoming_messages[-1].content if incoming_messages else "")
        if user_msg:
            db.add(AgentChatMessage(user_id=int(current_user.id), role="user", content=_with_session(user_msg, session_id)))
        if reply:
            db.add(AgentChatMessage(user_id=int(current_user.id), role="assistant", content=_with_session(reply, session_id)))
        s = db.query(AgentChatSession).filter(AgentChatSession.user_id == int(current_user.id)).filter(AgentChatSession.id == session_id).first()
        if s:
            s.updated_at = datetime.utcnow()
            db.add(s)
        db.commit()
    finally:
        db.close()

    return AgentChatResponse(
        reply=reply,
        selected_style=selected_style,
        suggested_prompt=suggested_prompt or None,
        suggested_descriptions=suggested_descriptions or None,
        suggested_auto_prompt_audio_type=suggested_auto_type or None,
        song_json=song_json,
    )


@router.get("/agent/status", response_model=AgentStatusResponse)
async def agent_status():
    base_url = (settings.LLM_BASE_URL or "").strip()
    model = (settings.LLM_MODEL or "").strip()
    configured = bool(base_url and model)
    reachable = False
    if configured:
        try:
            r = requests.get(f"{base_url.rstrip('/')}/v1/models", timeout=2)
            reachable = r.status_code < 400
        except Exception:
            try:
                r = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=2)
                reachable = r.status_code < 400
            except Exception:
                reachable = False
    return AgentStatusResponse(configured=configured, base_url=base_url, model=model, reachable=reachable)


@router.get("/agent/history", response_model=AgentHistoryResponse)
async def agent_history(limit: int = 200, session_id: Optional[str] = None, current_user: User = Depends(get_current_user)):
    n = int(limit) if limit is not None else 200
    n = max(1, min(n, 1000))
    sid = _session_id_norm(session_id)
    db = SessionLocal()
    try:
        stmt = (
            select(AgentChatMessage)
            .where(AgentChatMessage.user_id == int(current_user.id))
            .order_by(AgentChatMessage.id.desc())
            .limit(n * 5)
        )
        rows = list(db.execute(stmt).scalars().all())
        rows.reverse()
        filtered: list[AgentHistoryItem] = []
        for r in rows:
            rsid, text = _split_session_content(r.content)
            if rsid != sid:
                continue
            filtered.append(AgentHistoryItem(role=r.role, content=text, created_at=r.created_at.isoformat()))
        items = filtered[-n:]
        return AgentHistoryResponse(items=items)
    finally:
        db.close()


@router.post("/agent/history/clear", response_model=dict)
async def clear_agent_history(session_id: Optional[str] = None, current_user: User = Depends(get_current_user)):
    sid = _session_id_norm(session_id)
    db = SessionLocal()
    try:
        if sid == "default":
            default_prefix = _session_prefix("default")
            db.execute(
                delete(AgentChatMessage).where(AgentChatMessage.user_id == int(current_user.id)).where(
                    (AgentChatMessage.content.like(default_prefix + "%")) | (~AgentChatMessage.content.like("__sid:%"))
                )
            )
        else:
            prefix = _session_prefix(sid)
            db.execute(
                delete(AgentChatMessage).where(AgentChatMessage.user_id == int(current_user.id)).where(AgentChatMessage.content.like(prefix + "%"))
            )
        db.commit()
        return {"code": 200}
    finally:
        db.close()


@router.get("/agent/sessions", response_model=AgentSessionsResponse)
async def list_agent_sessions(current_user: User = Depends(get_current_user)):
    db = SessionLocal()
    try:
        default = db.query(AgentChatSession).filter(AgentChatSession.user_id == int(current_user.id)).filter(AgentChatSession.id == "default").first()
        if not default:
            db.add(AgentChatSession(id="default", user_id=int(current_user.id), title="默认对话"))
            db.commit()
        stmt = (
            select(AgentChatSession)
            .where(AgentChatSession.user_id == int(current_user.id))
            .order_by(AgentChatSession.updated_at.desc(), AgentChatSession.created_at.desc())
        )
        rows = list(db.execute(stmt).scalars().all())
        items = [
            AgentSessionItem(id=r.id, title=r.title, created_at=r.created_at.isoformat(), updated_at=r.updated_at.isoformat())
            for r in rows
        ]
        return AgentSessionsResponse(items=items)
    finally:
        db.close()


@router.post("/agent/sessions", response_model=AgentSessionItem)
async def create_agent_session(payload: AgentSessionCreateRequest, current_user: User = Depends(get_current_user)):
    title = (payload.title or "").strip() or "新对话"
    sid = uuid.uuid4().hex[:16]
    db = SessionLocal()
    try:
        s = AgentChatSession(id=sid, user_id=int(current_user.id), title=title)
        db.add(s)
        db.commit()
        db.refresh(s)
        return AgentSessionItem(id=s.id, title=s.title, created_at=s.created_at.isoformat(), updated_at=s.updated_at.isoformat())
    finally:
        db.close()


@router.patch("/agent/sessions/{session_id}", response_model=AgentSessionItem)
async def update_agent_session(session_id: str, payload: AgentSessionUpdateRequest, current_user: User = Depends(get_current_user)):
    sid = _session_id_norm(session_id)
    title = (payload.title or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Empty title")
    db = SessionLocal()
    try:
        s = db.query(AgentChatSession).filter(AgentChatSession.user_id == int(current_user.id)).filter(AgentChatSession.id == sid).first()
        if not s:
            raise HTTPException(status_code=404, detail="Session not found")
        s.title = title
        db.add(s)
        db.commit()
        db.refresh(s)
        return AgentSessionItem(id=s.id, title=s.title, created_at=s.created_at.isoformat(), updated_at=s.updated_at.isoformat())
    finally:
        db.close()


@router.delete("/agent/sessions/{session_id}", response_model=dict)
async def delete_agent_session(session_id: str, current_user: User = Depends(get_current_user)):
    sid = _session_id_norm(session_id)
    if sid == "default":
        raise HTTPException(status_code=400, detail="Default session cannot be deleted")
    db = SessionLocal()
    try:
        s = db.query(AgentChatSession).filter(AgentChatSession.user_id == int(current_user.id)).filter(AgentChatSession.id == sid).first()
        if not s:
            raise HTTPException(status_code=404, detail="Session not found")
        prefix = _session_prefix(sid)
        db.execute(
            delete(AgentChatMessage).where(AgentChatMessage.user_id == int(current_user.id)).where(AgentChatMessage.content.like(prefix + "%"))
        )
        db.delete(s)
        db.commit()
        return {"code": 200}
    finally:
        db.close()
