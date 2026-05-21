from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import uuid
import json
import os
import base64
import io
import tempfile
import numpy as np
import soundfile as sf
import shutil
import threading
import requests
import subprocess
from typing import Any
from pydantic import BaseModel
try:
    from openai import OpenAI
except Exception:
    OpenAI = None
from app.services.levo_formatter import process_to_levo_format
from app.db.database import get_db
from app.db.database import SessionLocal
from app.models.models import (
    MediaAsset,
    SystemEvent,
    User,
    MusicGeneration,
    EmotionAnalysis,
    EmotionAnalysisMeta,
    EmotionFeedback,
    UserMBTIReport,
    ModelManagement,
)
from app.schemas.schemas_music import (
    MusicGenerateRequest, MusicTaskResponse, EmotionAnalyzeRequest, 
    EmotionAnalyzeResponse, MBTISummary, VisualizationInitResponse
)
from app.core.config import settings
from app.core.redis import enqueue_task, redis_client
from jose import jwt
from fastapi.security import OAuth2PasswordBearer

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/token")
REMOTE_TASK_LOCK = threading.Lock()
REMOTE_TASKS = {}
REMOTE_GENERATE_URL = os.getenv("REMOTE_GENERATE_URL", "http://127.0.0.1:6006/generate_music")
REMOTE_GENERATE_TIMEOUT_SECONDS = int(os.getenv("REMOTE_GENERATE_TIMEOUT_SECONDS", "600"))
REMOTE_CANCEL_URL_TEMPLATE = os.getenv("REMOTE_CANCEL_URL_TEMPLATE", "http://127.0.0.1:6006/cancel_music/{task_id}")
LYRICS_VALIDATION_MODE = (os.getenv("LYRICS_VALIDATION_MODE", "strict") or "strict").strip().lower()
LYRICS_AUTO_FORMAT_PLAIN = os.getenv("LYRICS_AUTO_FORMAT_PLAIN", "1").strip().lower() in {"1", "true", "yes", "on"}
LYRICS_MAX_LEN = int(os.getenv("LYRICS_MAX_LEN", "8000"))
LYRICS_SECTIONS_MIN = int(os.getenv("LYRICS_SECTIONS_MIN", "2"))
LYRICS_SECTIONS_MAX = int(os.getenv("LYRICS_SECTIONS_MAX", "60"))
LYRICS_LINES_MIN = int(os.getenv("LYRICS_LINES_MIN", "2"))
LYRICS_LINES_MAX = int(os.getenv("LYRICS_LINES_MAX", "80"))
LYRICS_REQUIRE_VERSE_CHORUS = os.getenv("LYRICS_REQUIRE_VERSE_CHORUS", "1").strip().lower() not in {"0", "false", "no", "off"}
QWEN_AUDIO_ENABLED = os.getenv("QWEN_AUDIO_ENABLED", "0").strip().lower() in {"1", "true", "yes", "on"}
QWEN_AUDIO_MODEL = (os.getenv("QWEN_AUDIO_MODEL", "qwen3.5-omni-flash") or "qwen3.5-omni-flash").strip()
QWEN_TEXT_MODEL = (os.getenv("QWEN_TEXT_MODEL", "") or "").strip() or QWEN_AUDIO_MODEL
QWEN_AUDIO_MAX_SECONDS = float(os.getenv("QWEN_AUDIO_MAX_SECONDS", "20") or "20")
QWEN_AUDIO_TARGET_SR = int(os.getenv("QWEN_AUDIO_TARGET_SR", "16000") or "16000")

QWEN_MOOD_TAGS = [
    "欢快",
    "忧郁",
    "紧张",
    "放松",
    "愤怒",
    "平静",
    "中性",
    "激昂",
    "治愈",
    "梦幻",
    "浪漫",
    "阴郁",
]


def _safe_task_id(value: str) -> str:
    s = "".join(ch for ch in str(value) if ch.isalnum() or ch in {"-", "_"})
    s = s[:64]
    if not s:
        raise ValueError("invalid task id")
    return s


def _normalize_lyrics_text(text: str) -> str:
    s = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    s = "\n".join([line.rstrip() for line in s.split("\n")]).strip()
    return s


def _validate_structured_lyrics(text: str, *, require_verse_chorus: bool = True, allow_plain: bool = False) -> str:
    s = _normalize_lyrics_text(text)
    if not s:
        raise HTTPException(status_code=400, detail="Empty lyrics")
    if LYRICS_VALIDATION_MODE == "off":
        if len(s) > LYRICS_MAX_LEN:
            raise HTTPException(status_code=400, detail="Lyrics too long")
        return s
    lowered = s.lower()
    if "**" in s or "```" in s or "###" in s:
        raise HTTPException(status_code=400, detail="Lyrics must not contain markdown")
    for line in s.splitlines():
        t = line.strip()
        if t.startswith(("* ", "- ", "1.", "2.", "3.", "4.", "5.")):
            raise HTTPException(status_code=400, detail="Lyrics must not contain list/bullets")
    has_semicolon = ";" in s or "；" in s
    has_brackets = "[" in s and "]" in s
    if has_semicolon and has_brackets:
        token_count = s.count("[")
        if LYRICS_VALIDATION_MODE == "strict" and not (LYRICS_SECTIONS_MIN <= token_count <= LYRICS_SECTIONS_MAX):
            raise HTTPException(status_code=400, detail=f"Lyrics token count should be {LYRICS_SECTIONS_MIN}-{LYRICS_SECTIONS_MAX} sections")
        if require_verse_chorus and ("[verse" not in lowered or "[chorus" not in lowered):
            raise HTTPException(status_code=400, detail="Lyrics should include [verse] and [chorus] sections")
        if len(s) > LYRICS_MAX_LEN:
            raise HTTPException(status_code=400, detail="Lyrics too long")
        return s
    tag_ok = any(l.strip().startswith("[") and "]" in l.strip() for l in s.splitlines())
    if not tag_ok and not (allow_plain or LYRICS_VALIDATION_MODE == "relaxed"):
        raise HTTPException(status_code=400, detail="Lyrics must include structure tags like [verse] / [chorus]")
    non_empty_lines = [l for l in s.splitlines() if l.strip()]
    if LYRICS_VALIDATION_MODE == "strict" and not (LYRICS_LINES_MIN <= len(non_empty_lines) <= LYRICS_LINES_MAX):
        raise HTTPException(status_code=400, detail=f"Lyrics should be {LYRICS_LINES_MIN}-{LYRICS_LINES_MAX} non-empty lines")
    if len(s) > LYRICS_MAX_LEN:
        raise HTTPException(status_code=400, detail="Lyrics too long")
    return s


def _resample_linear(y: np.ndarray, sr: int, target_sr: int) -> np.ndarray:
    if sr <= 0 or target_sr <= 0 or sr == target_sr:
        return y.astype(np.float32, copy=False)
    y = y.astype(np.float32, copy=False)
    n = int(round(len(y) * float(target_sr) / float(sr)))
    n = max(1, n)
    x_old = np.linspace(0.0, 1.0, num=len(y), endpoint=False, dtype=np.float32)
    x_new = np.linspace(0.0, 1.0, num=n, endpoint=False, dtype=np.float32)
    return np.interp(x_new, x_old, y).astype(np.float32, copy=False)


def _encode_wav_data_url(y: np.ndarray, sr: int, *, target_sr: int, max_seconds: float) -> str:
    sr = int(sr)
    if max_seconds and max_seconds > 0:
        max_len = int(sr * float(max_seconds))
        if max_len > 0:
            y = y[:max_len]
    y = _resample_linear(y, sr, int(target_sr))
    buf = io.BytesIO()
    sf.write(buf, y, int(target_sr), format="WAV", subtype="PCM_16")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:audio/wav;base64,{b64}"


def _strip_code_fences(s: str) -> str:
    t = (s or "").strip()
    if t.startswith("```"):
        lines = t.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    return t


def _extract_json_object(text: str) -> Optional[dict]:
    s = _strip_code_fences(text)
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    start = s.find("{")
    end = s.rfind("}")
    if start >= 0 and end > start:
        try:
            obj = json.loads(s[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None
    return None


def _qwen_audio_analyze(
    *,
    audio_data_url: str,
    filename: str,
    duration_seconds: float,
    sr: int,
    tempo: float,
    centroid_mean: float,
    labels_hint: list[str],
) -> Optional[dict]:
    if not (settings.DASHSCOPE_API_KEY and OpenAI is not None):
        return None
    client = OpenAI(
        api_key=settings.DASHSCOPE_API_KEY,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    )
    tags = "、".join(labels_hint)
    prompt = (
        "你将收到一段音乐音频。请完成音乐情感识别与生成反馈（用于后续音乐生成）。\n"
        f"- 音频文件名: {filename}\n"
        f"- 音频时长(秒): {duration_seconds:.2f}\n"
        f"- 采样率: {sr}\n"
        f"- 参考声学特征(可选参考): tempo≈{tempo:.1f} BPM, spectral_centroid≈{centroid_mean:.0f}Hz\n"
        "请严格输出 JSON（不要 markdown，不要额外文字），格式如下：\n"
        "{\n"
        '  "mood_tags": [{"tag":"标签","score":0-100}, ...],\n'
        '  "user_summary": "约50字中文总结",\n'
        '  "rationale": "1-3句理由",\n'
        '  "descriptions": "用于生成的英文逗号分隔关键词(genre/emotion/instrument等)",\n'
        '  "dynamic_keywords": ["词1","词2","词3","词4","词5","词6","词7","词8"]\n'
        "}\n"
        f'要求：mood_tags 的 tag 必须从以下词表中选择：{tags}；按 score 从高到低排序，最多输出 6 个。\n'
    )
    completion = client.chat.completions.create(
        model=QWEN_AUDIO_MODEL,
        messages=[
            {"role": "system", "content": "你是一个只能输出 JSON 的音乐情感识别与生成建议模型。"},
            {
                "role": "user",
                "content": [
                    {"type": "input_audio", "input_audio": {"data": audio_data_url, "format": "wav"}},
                    {"type": "text", "text": prompt},
                ],
            },
        ],
    )
    content = completion.choices[0].message.content if completion.choices else ""
    return _extract_json_object(content)


def _derive_cancel_template(generate_url: str) -> str:
    u = (generate_url or "").strip()
    if not u:
        return REMOTE_CANCEL_URL_TEMPLATE
    if u.endswith("/generate_music"):
        base = u[: -len("/generate_music")]
        return f"{base}/cancel_music/{{task_id}}"
    return REMOTE_CANCEL_URL_TEMPLATE


def _ensure_default_generation_model(db: Session) -> None:
    existing = (
        db.query(ModelManagement)
        .filter(ModelManagement.is_active == True)
        .filter(ModelManagement.model_type == "generation")
        .order_by(ModelManagement.is_default.desc(), ModelManagement.created_at.desc())
        .all()
    )
    if len(existing) == 0:
        item = ModelManagement(
            model_name="levo",
            model_type="generation",
            description="LeVo 远程生成接口（默认）",
            api_url=REMOTE_GENERATE_URL,
            is_active=True,
            is_default=True,
        )
        db.add(item)
        db.commit()
        return

    if len(existing) == 1:
        m = existing[0]
        updated = False
        if (m.model_name or "").strip().lower() != "levo":
            m.model_name = "levo"
            updated = True
        if not bool(m.is_default):
            m.is_default = True
            updated = True
        if not (m.api_url or "").strip():
            m.api_url = REMOTE_GENERATE_URL
            updated = True
        if updated:
            db.add(m)
            db.commit()


def _ensure_default_recognition_models(db: Session) -> None:
    existing = (
        db.query(ModelManagement)
        .filter(ModelManagement.is_active == True)
        .filter(ModelManagement.model_type == "recognition")
        .order_by(ModelManagement.is_default.desc(), ModelManagement.created_at.desc())
        .all()
    )
    prefer_qwen = bool((settings.DASHSCOPE_API_KEY or "").strip())
    gemma_model = next((m for m in existing if (m.model_name or "").strip().lower() in {"gemma", "gemma4"}), None)
    qwen_model = next((m for m in existing if (m.model_name or "").strip().lower() in {"qwen", "千问"}), None)

    if not gemma_model:
        item = ModelManagement(
            model_name="Gemma",
            model_type="recognition",
            description="Ollama(Gemma) 用于画像/MBTI文案生成",
            api_url="http://127.0.0.1:11434?model=gemma4:latest",
            is_active=True,
            is_default=False,
        )
        db.add(item)
        db.commit()
        existing.append(item)
        gemma_model = item

    if not qwen_model:
        item = ModelManagement(
            model_name="Qwen",
            model_type="recognition",
            description="千问（DashScope 兼容模式）用于画像/MBTI文案生成",
            api_url="https://dashscope.aliyuncs.com/compatible-mode?model=qwen-turbo",
            is_active=True,
            is_default=False,
        )
        db.add(item)
        db.commit()
        existing.append(item)
        qwen_model = item

    if qwen_model and (qwen_model.api_url or "").strip().startswith("https://dashscope.aliyuncs.com/compatible-mode/v1"):
        qwen_model.api_url = "https://dashscope.aliyuncs.com/compatible-mode?model=qwen-turbo"
        db.add(qwen_model)
        db.commit()

    defaults = [m for m in existing if bool(m.is_default)]
    if len(existing) <= 2:
        desired = qwen_model if prefer_qwen else gemma_model
        if desired:
            should_reset = False
            if len(defaults) == 0:
                should_reset = True
            elif len(defaults) == 1 and defaults[0].id != desired.id:
                should_reset = True
            if should_reset:
                for m in existing:
                    m.is_default = (m.id == desired.id)
                    db.add(m)
                db.commit()
    elif len(defaults) == 0 and len(existing) > 0:
        existing[0].is_default = True
        db.add(existing[0])
        db.commit()


def _select_generation_model_by_style(db: Session, style: Optional[str]) -> Optional[ModelManagement]:
    s = (style or "").strip()
    if not s:
        return None
    is_rock = ("摇滚" in s) or ("rock" in s.lower())
    if not is_rock:
        return None
    items = (
        db.query(ModelManagement)
        .filter(ModelManagement.is_active == True)
        .filter(ModelManagement.model_type == "generation")
        .order_by(ModelManagement.is_default.desc(), ModelManagement.created_at.desc())
        .all()
    )
    if not items:
        return None

    def score(m: ModelManagement) -> int:
        t = f"{m.model_name or ''} {m.description or ''} {m.api_url or ''}".lower()
        v = 0
        if "lora" in t:
            v += 100
        if "rock" in t or "摇滚" in t:
            v += 50
        if "baseline" in t or "base" in t:
            v -= 20
        return v

    best = max(items, key=score)
    return best if score(best) > 0 else None


def _request_remote_cancel(task_id: str) -> tuple[bool, str]:
    with REMOTE_TASK_LOCK:
        task = REMOTE_TASKS.get(task_id) or {}
        tmpl = task.get("cancel_url_template") or REMOTE_CANCEL_URL_TEMPLATE
    url = str(tmpl).format(task_id=task_id)
    try:
        resp = requests.post(url, timeout=2)
        if resp.status_code >= 400:
            return False, f"remote cancel http {resp.status_code}: {resp.text[:200]}"
        return True, resp.text[:200]
    except Exception as e:
        return False, str(e)


def _request_remote_cancel_background(task_id: str) -> None:
    ok, msg = _request_remote_cancel(task_id)
    with REMOTE_TASK_LOCK:
        task = REMOTE_TASKS.get(task_id)
        if not task:
            return
        task["cancel_response"] = msg
        if ok:
            task["status"] = "canceled"
            task["finished_at"] = datetime.utcnow().isoformat()


def _resolve_audio_ext(filename: str, content_type: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in {".wav", ".mp3", ".flac", ".ogg"}:
        return ext
    ct = (content_type or "").lower()
    if "flac" in ct:
        return ".flac"
    if "mpeg" in ct or "mp3" in ct:
        return ".mp3"
    if "ogg" in ct:
        return ".ogg"
    return ".wav"


def _persist_remote_generation(
    db: Session,
    user_id: int,
    prompt: str,
    style: Optional[str],
    title: Optional[str],
    valence: Optional[float],
    arousal: Optional[float],
    content: bytes,
    original_filename: Optional[str],
    content_type: Optional[str],
):
    ext = _resolve_audio_ext(original_filename or "", content_type or "")
    saved_filename = f"remote_{uuid.uuid4().hex[:12]}{ext}"
    os.makedirs(settings.STATIC_DIR, exist_ok=True)
    saved_path = os.path.join(settings.STATIC_DIR, saved_filename)
    with open(saved_path, "wb") as f:
        f.write(content)

    audio_url = f"/static/{saved_filename}"
    task_id = f"remote_{uuid.uuid4().hex[:8]}"
    prompt_text = prompt if not style else f"{prompt}\n[style]{style}"

    generation = MusicGeneration(
        task_id=task_id,
        user_id=user_id,
        prompt_text=prompt_text,
        target_valence=float(valence if valence is not None else 0.5),
        target_arousal=float(arousal if arousal is not None else 0.5),
        audio_url=audio_url,
        task_status="completed",
        completed_at=datetime.utcnow(),
    )
    db.add(generation)
    db.commit()
    db.refresh(generation)

    exists = db.query(MediaAsset).filter(MediaAsset.file_url == audio_url).first()
    if not exists:
        asset = MediaAsset(
            user_id=user_id,
            source_type="generation",
            generation_id=generation.id,
            analysis_id=None,
            file_url=audio_url,
            original_filename=original_filename or saved_filename,
            title=(title or "").strip() or f"远程生成作品 #{generation.id}",
            category=style,
            tags=None,
        )
        db.add(asset)
        db.commit()

    return generation


def _run_remote_generation_task(
    task_id: str,
    user_id: int,
    prompt: str,
    style: Optional[str],
    title: Optional[str],
    valence: Optional[float],
    arousal: Optional[float],
):
    with REMOTE_TASK_LOCK:
        task = REMOTE_TASKS.get(task_id)
        if not task:
            return
        task["status"] = "processing"
        generate_url = task.get("generate_url") or REMOTE_GENERATE_URL
        model_id = task.get("model_id")
        model_name = task.get("model_name")
        lora_dir = task.get("lora_dir")
        lora_scale = task.get("lora_scale")
        descriptions = task.get("descriptions")
        auto_prompt_audio_type = task.get("auto_prompt_audio_type")
        generate_type = task.get("generate_type")
        use_flash_attn = task.get("use_flash_attn")
        low_mem = task.get("low_mem")
        prompt_audio_payload = task.get("prompt_audio_payload")
        if prompt_audio_payload:
            task["prompt_audio_payload"] = None

    db = SessionLocal()
    try:
        style_label = (style or "").strip() or (auto_prompt_audio_type or "").strip() or "Auto"
        style_for_remote = "rock" if ("摇滚" in style_label) else style_label
        desc_parts = [style_label]
        if descriptions:
            desc_parts.append(str(descriptions).strip())
        if valence is not None:
            desc_parts.append(f"valence={valence}")
        if arousal is not None:
            desc_parts.append(f"arousal={arousal}")
        if lora_dir:
            desc_parts.append(f"lora_dir={lora_dir}")
        if lora_scale is not None:
            try:
                desc_parts.append(f"lora_scale={float(lora_scale)}")
            except Exception:
                pass

        payload_base = {
            "lyrics": prompt,
            "description": "；".join(desc_parts),
            "style": style_for_remote,
        }
        if auto_prompt_audio_type:
            payload_base["auto_prompt_audio_type"] = auto_prompt_audio_type
        if generate_type:
            payload_base["generate_type"] = generate_type
        if use_flash_attn is not None:
            payload_base["use_flash_attn"] = bool(use_flash_attn)
        if low_mem is not None:
            payload_base["low_mem"] = bool(low_mem)
        payload = dict(payload_base)
        if lora_dir:
            payload["lora_dir"] = lora_dir
        if lora_scale is not None:
            try:
                payload["lora_scale"] = float(lora_scale)
            except Exception:
                pass
        if prompt_audio_payload and isinstance(prompt_audio_payload, dict) and prompt_audio_payload.get("bytes"):
            files = {
                "prompt_audio_file": (
                    str(prompt_audio_payload.get("filename") or "prompt_audio.wav"),
                    prompt_audio_payload.get("bytes"),
                    str(prompt_audio_payload.get("content_type") or "application/octet-stream"),
                )
            }
            data = {k: str(v) for k, v in payload.items() if v is not None}
            resp = requests.post(
                generate_url,
                data=data,
                files=files,
                params={"task_id": task_id},
                headers={"X-Task-Id": task_id},
                timeout=REMOTE_GENERATE_TIMEOUT_SECONDS,
            )
            if resp.status_code in {404, 405, 415, 422}:
                resp = requests.post(
                    generate_url,
                    json=payload_base,
                    params={"task_id": task_id},
                    headers={"X-Task-Id": task_id},
                    timeout=REMOTE_GENERATE_TIMEOUT_SECONDS,
                )
        else:
            resp = requests.post(
                generate_url,
                json=payload,
                params={"task_id": task_id},
                headers={"X-Task-Id": task_id},
                timeout=REMOTE_GENERATE_TIMEOUT_SECONDS,
            )
        if resp.status_code != 200:
            raise RuntimeError(f"remote status {resp.status_code}: {resp.text[:200]}")
        content = resp.content
        if not content:
            raise RuntimeError("remote empty audio content")

        with REMOTE_TASK_LOCK:
            task = REMOTE_TASKS.get(task_id)
            if not task:
                return
            if task.get("cancel_requested"):
                task["cancel_sent"] = True
                task["status"] = "canceled"
                task["finished_at"] = datetime.utcnow().isoformat()
                return

        generation = _persist_remote_generation(
            db=db,
            user_id=user_id,
            prompt=prompt,
            style=style,
            title=title,
            valence=valence,
            arousal=arousal,
            content=content,
            original_filename=None,
            content_type=resp.headers.get("content-type", ""),
        )
        try:
            asset = (
                db.query(MediaAsset)
                .filter(MediaAsset.user_id == int(user_id))
                .filter(MediaAsset.source_type == "generation")
                .filter(MediaAsset.generation_id == int(generation.id))
                .first()
            )
            if asset:
                tags = asset.tags if isinstance(asset.tags, dict) else {}
                tags = dict(tags)
                if model_id is not None:
                    tags["model_id"] = model_id
                if model_name:
                    tags["model_name"] = model_name
                if generate_url:
                    tags["generate_url"] = generate_url
                if lora_dir:
                    tags["lora_dir"] = lora_dir
                if lora_scale is not None:
                    try:
                        tags["lora_scale"] = float(lora_scale)
                    except Exception:
                        pass
                if style_for_remote:
                    tags["style"] = style_for_remote
                asset.tags = tags
                asset.updated_at = datetime.utcnow()
                db.add(asset)
                db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass

        with REMOTE_TASK_LOCK:
            task = REMOTE_TASKS.get(task_id)
            if not task:
                return
            task["status"] = "completed"
            task["generation_id"] = generation.id
            task["audio_url"] = generation.audio_url
            task["source"] = "vocal"
            task["finished_at"] = datetime.utcnow().isoformat()
    except Exception as e:
        try:
            event = SystemEvent(level="error", source="api.remote.generate", message="remote generation failed", detail=str(e))
            db.add(event)
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
        with REMOTE_TASK_LOCK:
            task = REMOTE_TASKS.get(task_id)
            if task:
                if task.get("cancel_requested"):
                    task["status"] = "canceled"
                else:
                    task["status"] = "failed"
                    task["error"] = str(e)
                task["finished_at"] = datetime.utcnow().isoformat()
    finally:
        db.close()

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if hasattr(user, "is_active") and not user.is_active:
        raise HTTPException(status_code=403, detail="Inactive account")
    return user

# 1. Music Generation
@router.post("/music/generate", status_code=status.HTTP_202_ACCEPTED)
async def trigger_generation(
    request: MusicGenerateRequest, 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    task_id = f"gen_{uuid.uuid4().hex[:8]}"
    
    # Create DB entry
    generation = MusicGeneration(
        user_id=current_user.id,
        prompt_text=request.prompt,
        target_valence=0.5,
        target_arousal=float(request.intensity or 0.5),
        task_status="pending",
        task_id=task_id,
    )
    db.add(generation)
    db.commit()
    db.refresh(generation)
    
    # Queue Task
    payload = {
        "task_id": task_id,
        "generation_id": generation.id,
        "prompt": request.prompt,
        "duration": request.duration,
        "intensity": request.intensity,
        "user_id": current_user.id
    }
    enqueue_task("generate", payload)
    
    # Init Redis Status
    redis_client.hset(f"task:{task_id}", mapping={
        "status": "pending",
        "created_at": datetime.utcnow().isoformat()
    })
    
    return {"code": 200, "msg": "任务已提交队列", "data": {"task_id": task_id}}

@router.get("/music/tasks/{task_id}", response_model=dict)
async def get_task_info(task_id: str, db: Session = Depends(get_db)):
    redis_info = redis_client.hgetall(f"task:{task_id}")
    
    if not redis_info:
        # Fallback to DB
        gen = db.query(MusicGeneration).filter(MusicGeneration.task_id == task_id).first()
        if not gen:
            raise HTTPException(status_code=404, detail="Task not found")
        return {"code": 200, "data": {"status": "failed" if gen.task_status == 3 else "unknown"}}

    status_str = redis_info.get("status")
    if status_str == "done":
        gen = db.query(MusicGeneration).filter(MusicGeneration.task_id == task_id).first()
        if gen:
            return {
                "code": 200,
                "data": {
                    "status": "completed",
                    "generation_id": gen.id,
                    "vocal_url": gen.vocal_url,
                    "accomp_url": gen.accomp_url
                }
            }
    
    return {"code": 200, "data": {"status": status_str}}

@router.post("/music/analyze/{generation_id}", response_model=dict)
async def enqueue_generation_analysis(
    generation_id: int,
    source: str = "vocal",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    gen = db.query(MusicGeneration).filter(MusicGeneration.id == generation_id).first()
    if not gen or gen.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Generation not found")

    source = (source or "vocal").lower()
    if source not in {"vocal", "accomp"}:
        raise HTTPException(status_code=400, detail="Invalid source")

    audio_url = gen.audio_url
    if not audio_url:
        raise HTTPException(status_code=400, detail="Audio not ready")

    task_id = f"ana_{uuid.uuid4().hex[:8]}"
    payload = {
        "task_id": task_id,
        "generation_id": gen.id,
        "audio_url": audio_url,
        "user_id": current_user.id,
    }
    enqueue_task("analyze", payload)
    redis_client.hset(f"task:{task_id}", mapping={
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
        "generation_id": str(gen.id),
        "audio_url": audio_url,
    })

    return {"code": 200, "msg": "分析任务已提交队列", "data": {"task_id": task_id}}


@router.post("/music/remote/tasks/start", response_model=dict)
async def start_remote_generation_task(
    prompt: str = Form(...),
    title: Optional[str] = Form(None),
    style: Optional[str] = Form(None),
    descriptions: Optional[str] = Form(None),
    auto_prompt_audio_type: Optional[str] = Form(None),
    generate_type: Optional[str] = Form(None),
    use_flash_attn: Optional[bool] = Form(None),
    low_mem: Optional[bool] = Form(None),
    use_lora: Optional[bool] = Form(None),
    valence: Optional[float] = Form(None),
    arousal: Optional[float] = Form(None),
    client_task_id: Optional[str] = Form(None),
    model_id: Optional[int] = Form(None),
    lora_dir: Optional[str] = Form(None),
    lora_scale: Optional[float] = Form(None),
    prompt_audio_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    generate_type_norm = (generate_type or "").strip().lower() or None
    if generate_type_norm is not None and generate_type_norm not in {"mixed", "vocal", "bgm", "separate"}:
        raise HTTPException(status_code=400, detail="Invalid generate_type")
    require_verse_chorus = LYRICS_REQUIRE_VERSE_CHORUS
    if generate_type_norm == "bgm":
        require_verse_chorus = False
    allow_plain = generate_type_norm == "bgm"
    prompt_raw = (prompt or "").strip()
    if LYRICS_AUTO_FORMAT_PLAIN and (not allow_plain) and ("[" not in prompt_raw or "]" not in prompt_raw):
        prompt_raw = process_to_levo_format(prompt_raw)
    prompt = _validate_structured_lyrics(prompt_raw, require_verse_chorus=require_verse_chorus, allow_plain=allow_plain)
    if client_task_id:
        try:
            task_id = _safe_task_id(client_task_id)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid client_task_id")
    else:
        task_id = f"rgen_{uuid.uuid4().hex[:10]}"

    _ensure_default_generation_model(db)
    selected_model: Optional[ModelManagement] = None
    if model_id:
        selected_model = (
            db.query(ModelManagement)
            .filter(ModelManagement.id == int(model_id))
            .filter(ModelManagement.is_active == True)
            .filter(ModelManagement.model_type == "generation")
            .first()
        )
        if not selected_model:
            raise HTTPException(status_code=400, detail="Invalid model_id")
    else:
        selected_model = (
            db.query(ModelManagement)
            .filter(ModelManagement.is_active == True)
            .filter(ModelManagement.model_type == "generation")
            .order_by(ModelManagement.is_default.desc(), ModelManagement.created_at.desc())
            .first()
        )
        auto_model = _select_generation_model_by_style(db, style)
        if auto_model:
            selected_model = auto_model

    model_name = (selected_model.model_name if selected_model else "levo") if selected_model else "levo"
    generate_url = (selected_model.api_url if selected_model else None) or REMOTE_GENERATE_URL
    cancel_url_template = _derive_cancel_template(generate_url)

    style_label = (style or "").strip()
    is_rock_style = ("摇滚" in style_label) or ("rock" in style_label.lower())
    if use_lora is False:
        lora_dir = None
        lora_scale = None
    elif (not lora_dir) and is_rock_style:
        lora_dir = "rock"
    if (lora_scale is None) and is_rock_style and (use_lora is not False):
        lora_scale = 0.1

    prompt_audio_payload = None
    auto_prompt_audio_type_norm = (auto_prompt_audio_type or "").strip() or None
    if prompt_audio_file is not None:
        ext = _resolve_audio_ext(prompt_audio_file.filename or "", prompt_audio_file.content_type or "")
        data = await prompt_audio_file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Empty prompt_audio_file")
        if len(data) > 50 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="prompt_audio_file too large")
        filename = f"prompt_audio_{uuid.uuid4().hex[:12]}{ext}"
        prompt_audio_payload = {
            "filename": filename,
            "content_type": prompt_audio_file.content_type or "application/octet-stream",
            "bytes": data,
        }
        auto_prompt_audio_type_norm = None

    descriptions_norm = (descriptions or "").strip() or None
    with REMOTE_TASK_LOCK:
        if task_id in REMOTE_TASKS:
            raise HTTPException(status_code=409, detail="Task already exists")
        for t in REMOTE_TASKS.values():
            try:
                if int(t.get("user_id", -1)) != int(current_user.id):
                    continue
            except Exception:
                continue
            if t.get("status") in {"pending", "processing", "canceling"}:
                raise HTTPException(status_code=409, detail="Another generation task is running")
        REMOTE_TASKS[task_id] = {
            "task_id": task_id,
            "user_id": current_user.id,
            "title": (title or "").strip() or None,
            "model_id": int(selected_model.id) if selected_model else None,
            "model_name": model_name,
            "generate_url": generate_url,
            "cancel_url_template": cancel_url_template,
            "lora_dir": (lora_dir or "").strip() or None,
            "lora_scale": float(lora_scale) if lora_scale is not None else None,
            "descriptions": descriptions_norm,
            "auto_prompt_audio_type": auto_prompt_audio_type_norm,
            "generate_type": generate_type_norm,
            "use_flash_attn": bool(use_flash_attn) if use_flash_attn is not None else None,
            "low_mem": bool(low_mem) if low_mem is not None else None,
            "prompt_audio_payload": prompt_audio_payload,
            "status": "pending",
            "cancel_requested": False,
            "cancel_sent": False,
            "created_at": datetime.utcnow().isoformat(),
        }

    thread = threading.Thread(
        target=_run_remote_generation_task,
        args=(task_id, current_user.id, prompt, style, title, valence, arousal),
        daemon=True,
    )
    with REMOTE_TASK_LOCK:
        REMOTE_TASKS[task_id]["thread"] = thread
    thread.start()
    return {
        "code": 200,
        "data": {
            "task_id": task_id,
            "model_id": int(selected_model.id) if selected_model else None,
            "model_name": model_name,
            "generate_url": generate_url,
            "lora_dir": (lora_dir or "").strip() or None,
            "lora_scale": float(lora_scale) if lora_scale is not None else None,
            "descriptions": descriptions_norm,
            "auto_prompt_audio_type": auto_prompt_audio_type_norm,
            "generate_type": generate_type_norm,
            "use_flash_attn": bool(use_flash_attn) if use_flash_attn is not None else None,
            "low_mem": bool(low_mem) if low_mem is not None else None,
            "prompt_audio_file": bool(prompt_audio_payload),
        },
    }


@router.get("/music/remote/tasks/{task_id}", response_model=dict)
async def get_remote_generation_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
):
    with REMOTE_TASK_LOCK:
        task = REMOTE_TASKS.get(task_id)
        if not task or int(task.get("user_id", -1)) != int(current_user.id):
            raise HTTPException(status_code=404, detail="Task not found")
        data = {k: v for k, v in task.items() if k not in {"thread", "prompt_audio_payload"}}
        data["prompt_audio_file"] = bool(task.get("prompt_audio_payload"))
    return {"code": 200, "data": data}


@router.post("/music/remote/tasks/{task_id}/cancel", response_model=dict)
async def cancel_remote_generation_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
):
    with REMOTE_TASK_LOCK:
        task = REMOTE_TASKS.get(task_id)
        if not task or int(task.get("user_id", -1)) != int(current_user.id):
            raise HTTPException(status_code=404, detail="Task not found")
        if task.get("status") in {"completed", "failed", "canceled"}:
            return {"code": 200, "data": {"task_id": task_id, "status": task.get("status")}}
        task["cancel_requested"] = True
        task["status"] = "canceling"
        if not task.get("cancel_sent"):
            task["cancel_sent"] = True
            threading.Thread(target=_request_remote_cancel_background, args=(task_id,), daemon=True).start()
        status_now = task.get("status")
    return {"code": 200, "data": {"task_id": task_id, "status": status_now}}


@router.post("/music/save-remote", response_model=dict)
async def save_remote_generation(
    file: UploadFile = File(...),
    prompt: str = Form(...),
    title: Optional[str] = Form(None),
    style: Optional[str] = Form(None),
    valence: Optional[float] = Form(None),
    arousal: Optional[float] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        generation = _persist_remote_generation(
            db=db,
            user_id=current_user.id,
            prompt=prompt,
            style=style,
            title=title,
            valence=valence,
            arousal=arousal,
            content=content,
            original_filename=file.filename,
            content_type=file.content_type,
        )
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to save generation record")

    return {
        "code": 200,
        "data": {
            "generation_id": generation.id,
            "task_id": generation.task_id,
            "audio_url": generation.audio_url,
            "source": "vocal",
        },
    }

@router.get("/analysis/tasks/{task_id}", response_model=dict)
async def get_analysis_task_status(task_id: str):
    redis_info = redis_client.hgetall(f"task:{task_id}")
    if not redis_info:
        raise HTTPException(status_code=404, detail="Task not found")

    data = {"status": redis_info.get("status")}
    if redis_info.get("error"):
        data["error"] = redis_info.get("error")
    if redis_info.get("results"):
        try:
            data["results"] = json.loads(redis_info.get("results"))
        except Exception:
            data["results"] = redis_info.get("results")
    return {"code": 200, "data": data}

# 2. Emotion Analysis
@router.post("/emotion/analyze", response_model=dict)
async def analyze_emotion(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filename = file.filename or ""
    ext_from_name = os.path.splitext(filename)[1].lower()
    ct = (file.content_type or "").lower()
    if ext_from_name in {".wav", ".mp3", ".flac", ".ogg"}:
        ext = ext_from_name
    elif "flac" in ct:
        ext = ".flac"
    elif "mpeg" in ct or "mp3" in ct:
        ext = ".mp3"
    elif "ogg" in ct:
        ext = ".ogg"
    elif "wav" in ct:
        ext = ".wav"
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Empty file")

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    tmp_path = tmp.name
    tmp_conv_path = None
    try:
        tmp.write(contents)
        tmp.flush()
        tmp.close()

        ext_for_save = ext

        try:
            data, sr = sf.read(tmp_path, dtype="float32", always_2d=False)
        except Exception:
            if ext != ".flac":
                raise HTTPException(status_code=400, detail="Failed to read audio file")
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                raise HTTPException(status_code=400, detail="Failed to read audio file (flac decode unsupported)")
            tmp_conv = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            tmp_conv_path = tmp_conv.name
            tmp_conv.close()
            p = subprocess.run(
                [ffmpeg, "-y", "-i", tmp_path, "-ac", "1", "-ar", "44100", "-f", "wav", tmp_conv_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            if p.returncode != 0:
                raise HTTPException(status_code=400, detail=f"Failed to read audio file (ffmpeg): {(p.stderr or p.stdout or '')[:200]}")
            try:
                data, sr = sf.read(tmp_conv_path, dtype="float32", always_2d=False)
            except Exception:
                raise HTTPException(status_code=400, detail="Failed to read audio file (after ffmpeg)")
            ext_for_save = ".wav"

        saved_filename = f"upload_{uuid.uuid4().hex[:12]}{ext_for_save}"
        saved_path = os.path.join(settings.STATIC_DIR, saved_filename)
        try:
            shutil.copyfile(tmp_conv_path if (tmp_conv_path and ext_for_save == ".wav") else tmp_path, saved_path)
        except Exception:
            raise HTTPException(status_code=500, detail="Failed to store uploaded file")
        audio_url = f"/static/{saved_filename}"

        if isinstance(data, np.ndarray) and data.ndim == 2:
            y = np.mean(data, axis=1)
        else:
            y = data
        sr = int(sr)
        if y is None or len(y) == 0:
            raise HTTPException(status_code=400, detail="Invalid audio")
        duration_seconds = float(len(y)) / float(sr) if sr else 0.0
        if duration_seconds <= 0:
            raise HTTPException(status_code=400, detail="Invalid audio")

        def estimate_bpm(signal: np.ndarray, sample_rate: int) -> float:
            if signal is None or len(signal) == 0:
                return 0.0
            max_seconds = 30.0
            max_len = int(sample_rate * max_seconds)
            x = signal[:max_len]

            frame_seconds = 0.05
            frame_len = max(1, int(sample_rate * frame_seconds))
            env = np.abs(x)
            kernel = np.ones(frame_len, dtype=np.float32) / float(frame_len)
            env = np.convolve(env, kernel, mode="same")

            target_hz = 100
            step = max(1, int(sample_rate / target_hz))
            env_ds = env[::step].astype(np.float32)
            env_ds = env_ds - float(np.mean(env_ds))
            if np.all(env_ds == 0):
                return 0.0

            min_bpm = 60.0
            max_bpm = 180.0
            min_lag = int(round((60.0 / max_bpm) * target_hz))
            max_lag = int(round((60.0 / min_bpm) * target_hz))
            max_lag = min(max_lag, len(env_ds) - 1)
            if max_lag <= min_lag or max_lag <= 1:
                return 0.0

            best_lag = min_lag
            best_score = -1e18
            for lag in range(min_lag, max_lag + 1):
                a = env_ds[:-lag]
                b = env_ds[lag:]
                score = float(np.dot(a, b))
                if score > best_score:
                    best_score = score
                    best_lag = lag

            return 60.0 / (best_lag / target_hz)

        tempo = estimate_bpm(y, sr)

        def spectral_centroid_mean(signal: np.ndarray, sample_rate: int) -> float:
            if signal is None or len(signal) == 0:
                return 0.0
            max_seconds = 30.0
            max_len = int(sample_rate * max_seconds)
            x = signal[:max_len].astype(np.float32)

            frame_length = 2048
            hop_length = 512
            if len(x) < frame_length:
                frame_length = max(256, 2 ** int(np.floor(np.log2(max(1, len(x))))))
                hop_length = max(128, frame_length // 4)

            window = np.hanning(frame_length).astype(np.float32)
            freqs = np.fft.rfftfreq(frame_length, d=1.0 / sample_rate).astype(np.float32)

            centroids = []
            for start in range(0, len(x) - frame_length + 1, hop_length):
                frame = x[start : start + frame_length] * window
                mag = np.abs(np.fft.rfft(frame))
                denom = float(np.sum(mag))
                if denom <= 0:
                    continue
                centroids.append(float(np.sum(freqs * mag) / denom))

            if not centroids:
                return 0.0
            return float(np.mean(centroids))

        centroid_mean = spectral_centroid_mean(y, sr)

        def normalize(value: float, min_v: float, max_v: float) -> float:
            if max_v <= min_v:
                return 0.0
            v = (value - min_v) / (max_v - min_v)
            v = float(np.clip(v, 0.0, 1.0))
            return v * 2.0 - 1.0

        arousal_score = normalize(tempo, 60.0, 180.0)
        valence_score = normalize(centroid_mean, 500.0, 4000.0)

        v = valence_score
        a = arousal_score
        if v >= 0.3 and a >= 0.3:
            emotion_label = "欢快"
        elif v <= -0.3 and a >= 0.3:
            emotion_label = "愤怒"
        elif v >= 0.3 and a <= -0.3:
            emotion_label = "放松"
        elif v <= -0.3 and a <= -0.3:
            emotion_label = "忧郁"
        elif a >= 0.3:
            emotion_label = "紧张"
        elif a <= -0.3:
            emotion_label = "平静"
        else:
            emotion_label = "中性"

        qwen_data = None
        model_used = None
        if QWEN_AUDIO_ENABLED:
            try:
                audio_data_url = _encode_wav_data_url(y, sr, target_sr=QWEN_AUDIO_TARGET_SR, max_seconds=QWEN_AUDIO_MAX_SECONDS)
                qwen_data = _qwen_audio_analyze(
                    audio_data_url=audio_data_url,
                    filename=file.filename or "",
                    duration_seconds=duration_seconds,
                    sr=sr,
                    tempo=tempo,
                    centroid_mean=centroid_mean,
                    labels_hint=QWEN_MOOD_TAGS,
                )
                if isinstance(qwen_data, dict) and qwen_data.get("mood_tags"):
                    model_used = QWEN_AUDIO_MODEL
                    mood_tags = qwen_data.get("mood_tags") or []
                    if isinstance(mood_tags, list) and mood_tags:
                        top = mood_tags[0]
                        if isinstance(top, dict):
                            top_tag = str(top.get("tag") or "").strip()
                            if top_tag:
                                emotion_label = top_tag
            except Exception:
                qwen_data = None

        if qwen_data is None and settings.DASHSCOPE_API_KEY and OpenAI is not None:
            try:
                client = OpenAI(
                    api_key=settings.DASHSCOPE_API_KEY,
                    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                )
                prompt = f"""
                请作为一位专业的音乐情感分析师，结合当前音频提取的声学特征（tempo={tempo:.1f}bpm, centroid={centroid_mean:.0f}Hz，主情绪为"{emotion_label}"），
                对这段音乐进行深度语义分析。请严格按照以下 JSON 格式输出，不包含任何额外文本，不要用 markdown 格式包裹：
                {{
                  "user_summary": "一段约50字的温馨乐评，用感性的语言描述这首曲子的氛围。",
                  "discrete_emotions": {{
                    "Happy": 0~100的分数,
                    "Relaxed": 0~100的分数,
                    "Sad": 0~100的分数,
                    "Angry": 0~100的分数
                  }},
                  "flow_analysis": {{
                    "dynamic_keywords": ["词1", "词2", "词3", "词4", "词5", "词6", "词7", "词8"]
                  }}
                }}
                """
                completion = client.chat.completions.create(
                    model=QWEN_TEXT_MODEL,
                    messages=[
                        {'role': 'system', 'content': '你是一个只能输出 JSON 格式的专业音乐情感分析师。'},
                        {'role': 'user', 'content': prompt}
                    ]
                )
                result_text = completion.choices[0].message.content
                qwen_data = _extract_json_object(result_text)
                if isinstance(qwen_data, dict):
                    model_used = QWEN_TEXT_MODEL
            except Exception:
                qwen_data = None

        if not qwen_data:
            # Fallback Mock Data
            base_h = max(0, min(100, int((v + a) * 50 + 50)))
            base_r = max(0, min(100, int((v - a) * 50 + 50)))
            base_s = max(0, min(100, int((-v - a) * 50 + 50)))
            base_ang = max(0, min(100, int((-v + a) * 50 + 50)))
            
            keywords_map = {
                "欢快": ["阳光", "跳跃", "活力", "生机", "明媚", "希望", "热情", "轻快"],
                "放松": ["微风", "慵懒", "治愈", "柔和", "宁静", "舒缓", "漫步", "清澈"],
                "忧郁": ["雨滴", "回忆", "沉思", "孤单", "夜色", "叹息", "朦胧", "灰暗"],
                "愤怒": ["燃烧", "爆发", "力量", "冲突", "激烈", "宣泄", "狂野", "冲击"],
                "紧张": ["急促", "压迫", "悬念", "心跳", "暗流", "紧绷", "迷雾", "未知"],
                "平静": ["湖面", "白云", "呼吸", "空灵", "冥想", "无声", "静谧", "淡然"],
                "中性": ["寻常", "漫步", "平稳", "规律", "流淌", "日常", "前行", "微光"]
            }
            
            summaries_map = {
                "欢快": "这首曲子充满了阳光的味道，轻快的节奏仿佛让人置身于春日的午后，心情也跟着明媚起来。",
                "放松": "旋律如微风般拂过耳畔，带走了一天的疲惫，让人沉浸在无尽的温柔与治愈之中。",
                "忧郁": "音符间流露出淡淡的忧伤，像是在倾诉一段不为人知的心事，适合在安静的夜晚静静聆听。",
                "愤怒": "极具爆发力的节奏和充满张力的编曲，仿佛在宣泄内心的不满，充满了狂野的生命力。",
                "紧张": "急促的音符营造出强烈的悬念感，让人不自觉地屏住呼吸，跟随着旋律在暗流中摸索。",
                "平静": "音乐如一面无波的湖水，空灵而深邃，能让烦躁的心瞬间安定下来，回归最纯粹的宁静。",
                "中性": "平稳的律动如同日常的脚步，不急不躁，娓娓道来，陪伴你度过每一个寻常的瞬间。"
            }
            
            qwen_data = {
                "user_summary": summaries_map.get(emotion_label, "旋律独特，情感丰富。"),
                "discrete_emotions": {
                    "Happy": base_h,
                    "Relaxed": base_r,
                    "Sad": base_s,
                    "Angry": base_ang
                },
                "flow_analysis": {
                    "dynamic_keywords": keywords_map.get(emotion_label, ["旋律", "节奏", "情感"])
                }
            }
            model_used = model_used or "mock"
        else:
            if isinstance(qwen_data, dict) and qwen_data.get("mood_tags") and not qwen_data.get("discrete_emotions"):
                try:
                    mood_tags = qwen_data.get("mood_tags") or []
                    score_map: dict[str, float] = {}
                    if isinstance(mood_tags, list):
                        for item in mood_tags:
                            if not isinstance(item, dict):
                                continue
                            tag = str(item.get("tag") or "").strip()
                            try:
                                sc = float(item.get("score"))
                            except Exception:
                                sc = 0.0
                            if tag:
                                score_map[tag] = max(score_map.get(tag, 0.0), sc)
                    def _s(*keys: str) -> int:
                        return int(max(0.0, min(100.0, max(score_map.get(k, 0.0) for k in keys))))
                    qwen_data["discrete_emotions"] = {
                        "Happy": _s("欢快", "激昂"),
                        "Relaxed": _s("放松", "平静", "治愈"),
                        "Sad": _s("忧郁", "阴郁"),
                        "Angry": _s("愤怒", "紧张"),
                    }
                except Exception:
                    pass

        try:
            record = EmotionAnalysis(
                user_id=current_user.id,
                generation_id=None,
                audio_source_url=audio_url,
                valence_score=float(round(valence_score, 4)),
                arousal_score=float(round(arousal_score, 4)),
                emotion_label=emotion_label,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
            raise HTTPException(status_code=500, detail="Failed to save analysis record")

        try:
            meta = db.query(EmotionAnalysisMeta).filter(EmotionAnalysisMeta.analysis_id == int(record.id)).first()
            if not meta:
                meta = EmotionAnalysisMeta(analysis_id=int(record.id), user_id=int(current_user.id))
            if isinstance(qwen_data, dict):
                meta.model_name = str(model_used or (QWEN_AUDIO_MODEL if QWEN_AUDIO_ENABLED else "")).strip() or None
                meta.raw_qwen_data = qwen_data
                meta.mood_tags = qwen_data.get("mood_tags")
                meta.descriptions = qwen_data.get("descriptions")
                meta.user_summary = qwen_data.get("user_summary")
                meta.rationale = qwen_data.get("rationale")
                meta.dynamic_keywords = qwen_data.get("dynamic_keywords") or ((qwen_data.get("flow_analysis") or {}).get("dynamic_keywords") if isinstance(qwen_data.get("flow_analysis"), dict) else None)
            db.add(meta)
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass

        try:
            exists = db.query(MediaAsset).filter(MediaAsset.file_url == audio_url).first()
            if not exists:
                asset = MediaAsset(
                    user_id=current_user.id,
                    source_type="upload",
                    generation_id=None,
                    analysis_id=record.id,
                    file_url=audio_url,
                    original_filename=file.filename,
                    title=file.filename or "上传音频",
                    category=None,
                    tags=None,
                )
                db.add(asset)
                db.commit()
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass
            try:
                event = SystemEvent(level="error", source="api.emotion.analyze", message="asset save failed", detail=str(e))
                db.add(event)
                db.commit()
            except Exception:
                try:
                    db.rollback()
                except Exception:
                    pass

        return {
            "code": 200,
            "data": {
                "analysis_id": record.id,
                "audio_url": audio_url,
                "emotion_label": emotion_label,
                "qwen_data": qwen_data,
            },
        }
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        if tmp_conv_path:
            try:
                os.unlink(tmp_conv_path)
            except Exception:
                pass


class EmotionFeedbackIn(BaseModel):
    analysis_id: int
    is_accepted: bool = True
    selected_mood_tags: Optional[Any] = None
    selected_descriptions: Optional[str] = None
    note: Optional[str] = None


@router.post("/emotion/feedback", response_model=dict)
async def submit_emotion_feedback(
    payload: EmotionFeedbackIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    a = db.query(EmotionAnalysis).filter(EmotionAnalysis.id == int(payload.analysis_id)).first()
    if not a or int(a.user_id) != int(current_user.id):
        raise HTTPException(status_code=404, detail="Analysis not found")
    fb = EmotionFeedback(
        user_id=int(current_user.id),
        analysis_id=int(payload.analysis_id),
        is_accepted=bool(payload.is_accepted),
        selected_mood_tags=payload.selected_mood_tags,
        selected_descriptions=(payload.selected_descriptions or "").strip() or None,
        note=(payload.note or "").strip() or None,
    )
    try:
        db.add(fb)
        db.commit()
        db.refresh(fb)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to save feedback")
    return {"code": 200, "data": {"feedback_id": fb.id}}

# 3. User Profile & MBTI
@router.get("/users/profile/mbti", response_model=dict)
async def get_user_mbti(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Fetch from reports table or calculate on the fly
    report = db.query(UserMBTIReport).filter(UserMBTIReport.user_id == current_user.id).order_by(UserMBTIReport.created_at.desc()).first()
    
    return {
        "code": 200,
        "data": {
            "current_mbti": current_user.mbti_type,
            "description": f"您的个人情感画像正在基于生成记录持续沉淀中。",
            "recent_trajectory": report.emotion_trajectory if report else []
        }
    }

# 4. Visualization Init
@router.get("/visualization/init/{generation_id}", response_model=dict)
async def get_vis_init(generation_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    gen = db.query(MusicGeneration).filter(MusicGeneration.id == generation_id).first()
    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")
    
    analysis = (
        db.query(EmotionAnalysis)
        .filter(EmotionAnalysis.generation_id == generation_id)
        .filter(EmotionAnalysis.user_id == int(current_user.id))
        .order_by(EmotionAnalysis.created_at.desc())
        .first()
    )
    
    base_color = "#FFD700" # Default warm gold
    particle_speed = 0.3
    
    if analysis:
        meta = (
            db.query(EmotionAnalysisMeta)
            .filter(EmotionAnalysisMeta.analysis_id == int(analysis.id))
            .filter(EmotionAnalysisMeta.user_id == int(current_user.id))
            .first()
        )
        top_tag = (analysis.emotion_label or "").strip()
        if meta and isinstance(meta.mood_tags, list) and meta.mood_tags:
            top = meta.mood_tags[0]
            if isinstance(top, dict):
                top_tag = (str(top.get("tag") or "").strip() or top_tag)
            elif isinstance(top, str):
                top_tag = (str(top).strip() or top_tag)
        tag = (top_tag or "").strip()
        warm = {"欢快", "激昂", "热血", "浪漫", "梦幻", "温暖"}
        cool = {"忧郁", "悲伤", "阴郁", "压抑"}
        calm = {"平静", "放松", "治愈", "舒缓"}
        tense = {"紧张", "愤怒", "焦虑", "激烈"}
        if tag in warm:
            base_color = "#F59E0B"
        elif tag in cool:
            base_color = "#3B82F6"
        elif tag in calm:
            base_color = "#10B981"
        elif tag in tense:
            base_color = "#EF4444"

        de = None
        if meta and isinstance(meta.raw_qwen_data, dict):
            de = meta.raw_qwen_data.get("discrete_emotions")
        if isinstance(de, dict):
            try:
                happy = float(de.get("Happy") or 0.0)
                angry = float(de.get("Angry") or 0.0)
                energy01 = max(0.0, min(1.0, (happy + angry) / 200.0))
                particle_speed = 0.1 + energy01 * 0.8
            except Exception:
                pass
    
    return {
        "code": 200,
        "data": {
            "base_color": base_color,
            "particle_speed_base": particle_speed,
            "vocal_url": gen.vocal_url,
            "accomp_url": gen.accomp_url
        }
    }

@router.get("/public/models")
async def get_public_models(model_type: str = None, db: Session = Depends(get_db)):
    """Fetch active models for frontend dropdowns."""
    try:
        if model_type == "generation" or model_type is None:
            _ensure_default_generation_model(db)
        if model_type == "recognition" or model_type is None:
            _ensure_default_recognition_models(db)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    q = db.query(ModelManagement).filter(ModelManagement.is_active == True)
    if model_type:
        q = q.filter(ModelManagement.model_type == model_type)
    models = q.order_by(ModelManagement.is_default.desc(), ModelManagement.created_at.desc()).all()
    
    return {
        "models": [
            {
                "id": m.id,
                "model_name": m.model_name,
                "model_type": m.model_type,
                "description": m.description,
                "api_url": m.api_url,
                "is_default": m.is_default
            } for m in models
        ]
    }
