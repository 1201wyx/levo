import argparse
import os
import random
import subprocess


AUDIO_EXTS = [".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg"]


def is_audio_file(path: str) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext) for ext in AUDIO_EXTS)


def list_audio_files(root_dir: str):
    out = []
    for root, _, files in os.walk(root_dir):
        for name in files:
            p = os.path.join(root, name)
            if os.path.isfile(p) and is_audio_file(p):
                out.append(p)
    out.sort()
    return out


def run(cmd):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{proc.stderr[:2000]}")
    return proc.stdout.strip()


def ffprobe_duration_seconds(path: str) -> float:
    out = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ]
    )
    try:
        return float(out)
    except ValueError as exc:
        raise RuntimeError(f"ffprobe duration parse failed for {path}: {out}") from exc


def ffmpeg_extract(in_path: str, out_path: str, start: float, duration: float, sample_rate: int):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start:.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        in_path,
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        out_path,
    ]
    run(cmd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", required=True, help="输入音频目录（递归扫描）")
    parser.add_argument("--out-dir", required=True, help="输出目录（生成 wav）")
    parser.add_argument("--min-sec", type=float, default=30.0)
    parser.add_argument("--max-sec", type=float, default=60.0)
    parser.add_argument("--target-sec", type=float, default=45.0, help="裁剪目标时长（建议 30~60）")
    parser.add_argument("--sample-rate", type=int, default=48000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-files", type=int, default=0, help="最多处理多少条（0 表示不限制）")
    args = parser.parse_args()

    if args.target_sec < args.min_sec or args.target_sec > args.max_sec:
        raise RuntimeError("target-sec 必须在 min-sec 和 max-sec 之间")

    random.seed(args.seed)
    files = list_audio_files(args.in_dir)
    if not files:
        raise RuntimeError(f"输入目录没有找到音频文件: {args.in_dir}")

    processed = 0
    skipped_short = 0
    failed = 0

    for idx, in_path in enumerate(files):
        if args.max_files and processed >= args.max_files:
            break
        rel = os.path.relpath(in_path, args.in_dir)
        base, _ = os.path.splitext(rel)
        out_path = os.path.join(args.out_dir, base + ".wav")

        try:
            dur = ffprobe_duration_seconds(in_path)
            if dur < args.min_sec:
                skipped_short += 1
                continue
            use_dur = min(args.target_sec, dur)
            max_start = max(0.0, dur - use_dur)
            start = random.uniform(0.0, max_start) if max_start > 0 else 0.0
            ffmpeg_extract(in_path, out_path, start=start, duration=use_dur, sample_rate=args.sample_rate)
            processed += 1
        except Exception:
            failed += 1
            continue

    print("total_found:", len(files))
    print("processed:", processed)
    print("skipped_short:", skipped_short)
    print("failed:", failed)
    print("out_dir:", args.out_dir)


if __name__ == "__main__":
    main()

