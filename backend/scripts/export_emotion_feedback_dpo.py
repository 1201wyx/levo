import argparse
import json
import os
import sys
from typing import Any, Optional

from sqlalchemy.orm import Session

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app.db.database import SessionLocal
from app.models.models import EmotionAnalysis, EmotionAnalysisMeta, EmotionFeedback


def _norm_tags(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, list):
        out: list[str] = []
        for x in v:
            if isinstance(x, str):
                t = x.strip()
                if t:
                    out.append(t)
                continue
            if isinstance(x, dict):
                t = str(x.get("tag") or "").strip()
                if t:
                    out.append(t)
        return out
    if isinstance(v, str):
        t = v.strip()
        return [t] if t else []
    return []


def _same_choice(a_tags: list[str], a_desc: str, b_tags: list[str], b_desc: str) -> bool:
    if (a_desc or "").strip() != (b_desc or "").strip():
        return False
    return _norm_tags(a_tags) == _norm_tags(b_tags)


def _dump_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _build_prompt(*, audio_url: str, candidate: dict[str, Any]) -> str:
    payload = {
        "audio_url": audio_url,
        "candidate": {
            "mood_tags": candidate.get("mood_tags"),
            "descriptions": candidate.get("descriptions"),
            "user_summary": candidate.get("user_summary"),
            "rationale": candidate.get("rationale"),
            "dynamic_keywords": candidate.get("dynamic_keywords"),
        },
        "instruction": (
            "你将基于音频与候选结果，输出更符合用户偏好的 JSON。"
            "只输出 JSON，不要 markdown，不要多余文字。"
            '格式：{"mood_tags":[{"tag":"...","score":0~100},...],"descriptions":"..."}'
        ),
    }
    return _dump_json(payload)


def export_dpo(db: Session, output_jsonl: str, *, only_with_edits: bool) -> int:
    q = (
        db.query(EmotionFeedback, EmotionAnalysis, EmotionAnalysisMeta)
        .join(EmotionAnalysis, EmotionAnalysis.id == EmotionFeedback.analysis_id)
        .outerjoin(
            EmotionAnalysisMeta,
            (EmotionAnalysisMeta.analysis_id == EmotionAnalysis.id)
            & (EmotionAnalysisMeta.user_id == EmotionAnalysis.user_id),
        )
        .order_by(EmotionFeedback.created_at.asc())
    )

    os.makedirs(os.path.dirname(os.path.abspath(output_jsonl)) or ".", exist_ok=True)
    wrote = 0
    with open(output_jsonl, "w", encoding="utf-8") as f:
        for fb, ana, meta in q.all():
            raw = meta.raw_qwen_data if meta and isinstance(meta.raw_qwen_data, dict) else {}
            cand_tags = raw.get("mood_tags")
            cand_desc = str(raw.get("descriptions") or "").strip()

            sel_tags = fb.selected_mood_tags
            sel_desc = str(fb.selected_descriptions or "").strip()
            if not _norm_tags(sel_tags) and not sel_desc:
                continue

            chosen = dict(raw) if isinstance(raw, dict) else {}
            if _norm_tags(sel_tags):
                chosen["mood_tags"] = [{"tag": t, "score": 100} for t in _norm_tags(sel_tags)]
            if sel_desc:
                chosen["descriptions"] = sel_desc

            if only_with_edits and _same_choice(_norm_tags(sel_tags), sel_desc, _norm_tags(cand_tags), cand_desc):
                continue

            prompt = _build_prompt(audio_url=str(ana.audio_source_url or ""), candidate=raw if isinstance(raw, dict) else {})
            out = {
                "prompt": prompt,
                "chosen": _dump_json(chosen),
                "rejected": _dump_json(raw if isinstance(raw, dict) else {}),
                "meta": {
                    "feedback_id": int(fb.id),
                    "analysis_id": int(ana.id),
                    "user_id": int(fb.user_id),
                    "is_accepted": bool(fb.is_accepted),
                },
            }
            f.write(_dump_json(out) + "\n")
            wrote += 1
    return wrote


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output_jsonl", required=True)
    p.add_argument("--only_with_edits", action="store_true")
    args = p.parse_args()

    db = SessionLocal()
    try:
        wrote = export_dpo(db, args.output_jsonl, only_with_edits=bool(args.only_with_edits))
    finally:
        db.close()
    print(f"wrote={wrote} to {args.output_jsonl}")


if __name__ == "__main__":
    main()
