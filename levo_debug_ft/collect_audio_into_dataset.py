import argparse
import os
import shutil
import subprocess
import uuid


AUDIO_EXTS = [".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg"]


def is_audio_file(path: str) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext) for ext in AUDIO_EXTS)


def iter_audio_files(root_dir: str):
    for root, _, files in os.walk(root_dir):
        for name in files:
            p = os.path.join(root, name)
            if os.path.isfile(p) and is_audio_file(p):
                yield p


def run(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[:2000])
    return (proc.stdout or "").strip()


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
    return float(out)


def safe_makedirs(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", required=True)
    parser.add_argument("--out-raw-dir", required=True)
    parser.add_argument("--min-sec", type=float, default=30.0)
    parser.add_argument("--max-files", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    safe_makedirs(args.out_raw_dir)

    total = 0
    copied = 0
    skipped_short = 0
    failed = 0

    for p in sorted(iter_audio_files(args.in_dir)):
        total += 1
        if args.max_files and copied >= args.max_files:
            break

        try:
            dur = None
            try:
                dur = ffprobe_duration_seconds(p)
            except Exception:
                dur = None

            if dur is not None and dur < args.min_sec:
                skipped_short += 1
                continue

            ext = os.path.splitext(p)[1].lower()
            if ext not in AUDIO_EXTS:
                ext = ".wav"
            out_name = f"{uuid.uuid4().hex}{ext}"
            out_path = os.path.join(args.out_raw_dir, out_name)
            if not args.dry_run:
                shutil.copy2(p, out_path)
            copied += 1
        except Exception:
            failed += 1
            continue

    print("total_found:", total)
    print("copied:", copied)
    print("skipped_short:", skipped_short)
    print("failed:", failed)
    print("out_raw_dir:", args.out_raw_dir)


if __name__ == "__main__":
    main()

