import argparse
import json
import re
from pathlib import Path


AUTO_PROMPT_TYPES = [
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
]


def _read_lines(p: Path) -> list[str]:
    return [x.strip() for x in p.read_text(encoding="utf-8", errors="ignore").splitlines() if x.strip()]


def _guess_auto_type(descriptions: str) -> str:
    low = (descriptions or "").lower()
    if "rock" in low or "arena rock" in low or "hard rock" in low:
        return "Rock"
    if "metal" in low or "metalcore" in low:
        return "Metal"
    if "electronic" in low or "edm" in low or "house" in low or "trance" in low:
        return "Electronic"
    if "hip hop" in low or "hip-hop" in low or "trap" in low or "boom bap" in low:
        return "Hip-Hop"
    if "jazz" in low or "bossa nova" in low:
        return "Jazz"
    if "latin" in low or "reggaeton" in low or "salsa" in low:
        return "Latin"
    if "country" in low or "bluegrass" in low:
        return "Country"
    if "funk" in low:
        return "Funk"
    if "soundtrack" in low or "cinematic" in low or "orchestral" in low:
        return "Soundtrack"
    if "ballad" in low:
        return "Ballad"
    if "pop" in low:
        return "Pop"
    return "Auto"


def _is_structured_lyrics(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return False
    lowered = s.lower()
    if (";" not in s) and ("；" not in s):
        return False
    if "[verse" not in lowered or "[chorus" not in lowered:
        return False
    return True


def _make_user_prompt(descriptions: str) -> str:
    return (
        "请根据下面的 descriptions 生成一首中文歌曲的可控歌词，并满足 LeVo JSONL 规范。\n"
        "要求：\n"
        "1) 输出先给 2-4 条可执行建议（节奏/配器/结构）。\n"
        "2) 最后一行只输出一行 JSON（不要 markdown）。\n"
        "3) JSON 必须包含 lyrics/descriptions/auto_prompt_audio_type。\n"
        "4) lyrics 必须是分号分隔的 gt_lyric 结构串，且必须包含[verse]与[chorus]。\n"
        f"descriptions: {descriptions}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project_root", type=str, required=True)
    parser.add_argument("--in_jsonl", type=str, default="levo_debug_ft/test100_v2_sg_des.jsonl")
    parser.add_argument("--out_jsonl", type=str, default="deploy/gemma_sft/train_messages.jsonl")
    parser.add_argument("--max_items", type=int, default=200)
    args = parser.parse_args()

    root = Path(args.project_root).resolve()
    src = (root / args.in_jsonl).resolve()
    out = (root / args.out_jsonl).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    kept = 0
    with src.open("r", encoding="utf-8", errors="ignore") as f, out.open("w", encoding="utf-8") as w:
        for line in f:
            if kept >= args.max_items:
                break
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            descriptions = str(obj.get("descriptions") or "").strip()
            lyrics = str(obj.get("gt_lyric") or "").strip()
            if not descriptions or not lyrics:
                continue
            if not _is_structured_lyrics(lyrics):
                continue
            auto_type = _guess_auto_type(descriptions)
            if auto_type not in AUTO_PROMPT_TYPES:
                auto_type = "Auto"

            assistant = (
                "建议：\n"
                "1) 主歌保持稳定推进，副歌提升密度与能量。\n"
                "2) 选择与 descriptions 匹配的核心配器并减少无关元素。\n"
                "3) 结构至少包含 intro/verse/chorus/bridge/final-chorus/outro 中的若干段落。\n"
                + json.dumps(
                    {
                        "lyrics": lyrics,
                        "descriptions": descriptions,
                        "auto_prompt_audio_type": auto_type,
                    },
                    ensure_ascii=False,
                )
            )
            record = {
                "messages": [
                    {"role": "system", "content": "你是中文歌词写作助手，输出必须严格按用户要求的 JSON 格式。"},
                    {"role": "user", "content": _make_user_prompt(descriptions)},
                    {"role": "assistant", "content": assistant},
                ]
            }
            w.write(json.dumps(record, ensure_ascii=False) + "\n")
            kept += 1

    print(f"wrote: {out} items={kept}")


if __name__ == "__main__":
    main()

