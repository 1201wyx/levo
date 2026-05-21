import argparse
import json
import os
import random


AUDIO_EXTS = [".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg"]
ID_SUFFIXES = [
    "_song",
    "_vocal",
    "_bgm",
    "-song",
    "-vocal",
    "-bgm",
]


def is_audio_file(path: str) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext) for ext in AUDIO_EXTS)


def stem_name(path: str) -> str:
    base = os.path.basename(path)
    name, _ = os.path.splitext(base)
    for suf in ID_SUFFIXES:
        if name.endswith(suf):
            name = name[: -len(suf)]
            break
    return name


def list_audio_files(dir_path: str, recursive: bool = True):
    if not dir_path or not os.path.isdir(dir_path):
        return []
    out = []
    if recursive:
        for root, _, files in os.walk(dir_path):
            for entry in files:
                p = os.path.join(root, entry)
                if os.path.isfile(p) and is_audio_file(p):
                    out.append(p)
    else:
        for entry in os.listdir(dir_path):
            p = os.path.join(dir_path, entry)
            if os.path.isfile(p) and is_audio_file(p):
                out.append(p)
    out.sort()
    return out


def load_meta_jsonl(path: str):
    if not path:
        return {}
    meta = {}
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"{path} 第 {line_no} 行 JSON 解析失败: {exc}") from exc
            if "id" not in obj or not str(obj["id"]).strip():
                raise RuntimeError(f"{path} 第 {line_no} 行缺少 id")
            meta[str(obj["id"])] = obj
    return meta


def pick_by_stem(files):
    mapping = {}
    for p in files:
        mapping[stem_name(p)] = p
    return mapping


def write_jsonl(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio-root", required=True, help="包含 song/vocal/bgm 子目录的根目录")
    parser.add_argument("--out-train", required=True, help="输出 train jsonl 路径")
    parser.add_argument("--out-val", required=True, help="输出 val jsonl 路径")
    parser.add_argument("--meta-jsonl", default="", help="可选：包含 id/text/description 的元数据 jsonl")
    parser.add_argument("--val-ratio", type=float, default=0.1, help="验证集比例")
    parser.add_argument("--seed", type=int, default=42, help="随机种子")
    parser.add_argument("--require-stems", action="store_true", help="要求每条样本必须同时存在 vocal 与 bgm")
    parser.add_argument("--default-text", default="音乐生成训练样本", help="无 meta 时填充 text")
    parser.add_argument("--default-description", default="unknown", help="无 meta 时填充 description")
    parser.add_argument("--recursive", action=argparse.BooleanOptionalAction, default=True, help="是否递归扫描子目录")
    args = parser.parse_args()

    song_dir = os.path.join(args.audio_root, "song")
    vocal_dir = os.path.join(args.audio_root, "vocal")
    bgm_dir = os.path.join(args.audio_root, "bgm")

    song_files = list_audio_files(song_dir, recursive=args.recursive)
    if not song_files:
        raise RuntimeError(f"song 目录为空或不存在: {song_dir}")

    vocal_map = pick_by_stem(list_audio_files(vocal_dir, recursive=args.recursive))
    bgm_map = pick_by_stem(list_audio_files(bgm_dir, recursive=args.recursive))
    meta = load_meta_jsonl(args.meta_jsonl)

    records = []
    missing_vocal = 0
    missing_bgm = 0
    missing_meta = 0

    for song_path in song_files:
        sid = stem_name(song_path)
        vocal_path = vocal_map.get(sid)
        bgm_path = bgm_map.get(sid)

        if args.require_stems and (not vocal_path or not bgm_path):
            continue

        if not vocal_path:
            missing_vocal += 1
        if not bgm_path:
            missing_bgm += 1

        meta_obj = meta.get(sid)
        if meta_obj:
            text = str(meta_obj.get("text", "")).strip()
            description = str(meta_obj.get("description", "")).strip()
            if not text:
                text = args.default_text
            if not description:
                description = args.default_description
        else:
            missing_meta += 1
            text = args.default_text
            description = args.default_description

        record = {
            "id": sid,
            "audio": song_path,
            "text": text,
            "description": description,
        }
        if vocal_path:
            record["vocal"] = vocal_path
        if bgm_path:
            record["bgm"] = bgm_path

        records.append(record)

    if not records:
        raise RuntimeError("没有生成任何样本，请检查目录结构或 require-stems 选项")

    random.seed(args.seed)
    random.shuffle(records)

    val_count = int(round(len(records) * args.val_ratio))
    val_count = max(1, val_count) if len(records) >= 10 else min(val_count, len(records))

    val_records = []
    train_records = []
    for idx, r in enumerate(records):
        if idx < val_count:
            r["split"] = "val"
            val_records.append(r)
        else:
            r["split"] = "train"
            train_records.append(r)

    write_jsonl(args.out_train, train_records)
    write_jsonl(args.out_val, val_records)

    print("total:", len(records))
    print("train:", len(train_records))
    print("val:", len(val_records))
    print("missing_meta:", missing_meta)
    print("missing_vocal:", missing_vocal)
    print("missing_bgm:", missing_bgm)


if __name__ == "__main__":
    main()
