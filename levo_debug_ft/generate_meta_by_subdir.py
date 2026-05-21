import argparse
import json
import os


def safe_text(s: str) -> str:
    try:
        b = s.encode("utf-8")
        return b.decode("utf-8")
    except Exception:
        try:
            b = s.encode("latin-1", errors="ignore")
            return b.decode("utf-8", errors="ignore")
        except Exception:
            return s


def stem_name(path: str) -> str:
    base = os.path.basename(path)
    name, _ = os.path.splitext(base)
    for suf in ("_song", "_vocal", "_bgm", "-song", "-vocal", "-bgm"):
        if name.endswith(suf):
            name = name[: -len(suf)]
            break
    return name


def iter_audio(root_dir: str, exts):
    for root, _, files in os.walk(root_dir):
        for f in files:
            if any(f.lower().endswith(ext) for ext in exts):
                yield os.path.join(root, f)


def write_jsonl(path: str, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--song-dir", required=True, help="song 音频目录（可含子目录 rock/chinese 等）")
    parser.add_argument("--out-meta", required=True, help="输出 meta.jsonl（包含 id/text/description）")
    parser.add_argument("--rock-key", default="rock", help="路径包含该关键字则归类为摇滚")
    parser.add_argument("--chinese-key", default="chinese", help="路径包含该关键字则归类为中国风")
    parser.add_argument("--ballad-key", default="ballad", help="路径包含该关键字则归类为抒情")
    parser.add_argument("--lang", choices=["en", "zh"], default="en", help="输出 text 的语言")
    parser.add_argument("--default-style", default="unknown", help="无法分类时的默认标签")
    args = parser.parse_args()

    exts = [".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg"]
    rows = []
    seen = set()

    for path in iter_audio(args.song_dir, exts):
        sid = stem_name(path)
        if sid in seen:
            continue
        seen.add(sid)

        low = path.lower()
        is_rock = (f"/{args.rock_key.lower()}/" in low) or (f"\\{args.rock_key.lower()}\\" in low) or (args.rock_key.lower() in low)
        is_chinese = (f"/{args.chinese_key.lower()}/" in low) or (f"\\{args.chinese_key.lower()}\\" in low) or (args.chinese_key.lower() in low)
        is_ballad = (f"/{args.ballad_key.lower()}/" in low) or (f"\\{args.ballad_key.lower()}\\" in low) or (args.ballad_key.lower() in low)

        if is_rock:
            description = "rock energetic guitar drums"
            text = (
                "Rock style track with clear drums and strong guitar/bass energy."
                if args.lang == "en"
                else "摇滚风格音乐，鼓点清晰，有吉他与贝斯的力度感，整体更有冲击力"
            )
        elif is_chinese:
            description = "chinese traditional guzheng erhu"
            text = (
                "Chinese traditional instrumental vibe with guzheng/erhu timbre and strong oriental mood."
                if args.lang == "en"
                else "中国风传统器乐氛围，旋律偏东方审美，古筝/二胡等音色突出，意境感明显"
            )
        elif is_ballad:
            description = "ballad slow warm piano strings"
            text = (
                "Ballad style track with slower tempo, warm tone, gentle vocal/piano and emotional atmosphere."
                if args.lang == "en"
                else "流行抒情风格音乐，节奏更慢更平稳，音色温暖，钢琴/弦乐更突出，情绪更细腻"
            )
        else:
            description = args.default_style
            text = "Music generation training sample" if args.lang == "en" else "音乐生成训练样本"

        rows.append({"id": sid, "text": safe_text(text), "description": description})

    if not rows:
        raise RuntimeError(f"未在目录中找到音频: {args.song_dir}")

    rows.sort(key=lambda x: x["id"])
    write_jsonl(args.out_meta, rows)
    print("meta_count:", len(rows))
    print("out:", args.out_meta)


if __name__ == "__main__":
    main()
