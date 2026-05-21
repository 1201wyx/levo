import argparse
import json
import math
import os
from collections import defaultdict
from typing import Any


def _safe_float(v: Any) -> float | None:
    try:
        if v is None:
            return None
        s = str(v).strip()
        if not s:
            return None
        return float(s)
    except Exception:
        return None


def _prompt_key(item: dict[str, Any]) -> tuple[str, str]:
    text = str(item.get("text") or item.get("prompt") or "").strip()
    desc = str(item.get("description") or item.get("descriptions") or "").strip()
    return text, desc


def _score_item(item: dict[str, Any], score_field: str) -> float | None:
    if score_field and score_field in item:
        s = _safe_float(item.get(score_field))
        if s is not None:
            return s

    v = _safe_float(item.get("valence_score"))
    a = _safe_float(item.get("arousal_score"))
    tv = _safe_float(item.get("target_valence"))
    ta = _safe_float(item.get("target_arousal"))
    if v is None or a is None:
        return None
    if tv is None or ta is None:
        return (v + a) / 2.0
    return -math.sqrt((v - tv) ** 2 + (a - ta) ** 2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input_jsonl", required=True)
    p.add_argument("--output_jsonl", required=True)
    p.add_argument("--score_field", default="score")
    p.add_argument("--top_k", type=int, default=1)
    p.add_argument("--bottom_k", type=int, default=1)
    p.add_argument("--max_pairs_per_prompt", type=int, default=4)
    p.add_argument("--min_score_gap", type=float, default=0.0)
    args = p.parse_args()

    rows: list[dict[str, Any]] = []
    with open(args.input_jsonl, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            rows.append(obj)

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        k = _prompt_key(r)
        if not k[0]:
            continue
        audio = str(r.get("audio") or r.get("audio_path") or r.get("file") or "").strip()
        if not audio:
            continue
        r["_audio"] = audio
        r["_score"] = _score_item(r, args.score_field)
        if r["_score"] is None:
            continue
        grouped[k].append(r)

    out_lines = 0
    os.makedirs(os.path.dirname(os.path.abspath(args.output_jsonl)) or ".", exist_ok=True)
    with open(args.output_jsonl, "w", encoding="utf-8") as out:
        for (text, desc), items in grouped.items():
            items = sorted(items, key=lambda x: float(x["_score"]), reverse=True)
            if len(items) < 2:
                continue
            winners = items[: max(1, args.top_k)]
            losers = items[-max(1, args.bottom_k) :]
            pairs = 0
            for w in winners:
                for l in losers:
                    if pairs >= int(args.max_pairs_per_prompt):
                        break
                    if float(w["_score"]) - float(l["_score"]) < float(args.min_score_gap):
                        continue
                    payload = {
                        "text": text,
                        "description": desc,
                        "winner_audio": w["_audio"],
                        "loser_audio": l["_audio"],
                        "winner_vocal": w.get("vocal"),
                        "winner_bgm": w.get("bgm"),
                        "loser_vocal": l.get("vocal"),
                        "loser_bgm": l.get("bgm"),
                        "winner_score": float(w["_score"]),
                        "loser_score": float(l["_score"]),
                    }
                    out.write(json.dumps(payload, ensure_ascii=False) + "\n")
                    out_lines += 1
                    pairs += 1
                if pairs >= int(args.max_pairs_per_prompt):
                    break

    print(f"wrote_pairs={out_lines} to {args.output_jsonl}")


if __name__ == "__main__":
    main()

