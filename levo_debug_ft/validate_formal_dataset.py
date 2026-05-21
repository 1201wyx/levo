import argparse
import json
import os
from collections import Counter

import torchaudio


REQUIRED_FIELDS = ["audio", "text", "description"]
RECOMMENDED_FIELDS = ["id", "split", "vocal", "bgm"]


def read_jsonl(path):
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                records.append((line_no, json.loads(line)))
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"{path} 第 {line_no} 行 JSON 解析失败: {exc}") from exc
    return records


def check_text_fields(line_no, record, errors, warnings):
    for field in REQUIRED_FIELDS:
        if field not in record:
            errors.append(f"第 {line_no} 行缺少必填字段: {field}")
            continue
        if not isinstance(record[field], str) or not record[field].strip():
            errors.append(f"第 {line_no} 行字段 {field} 不能为空字符串")

    for field in RECOMMENDED_FIELDS:
        if field in record and field in ("id", "split") and (not isinstance(record[field], str) or not record[field].strip()):
            warnings.append(f"第 {line_no} 行字段 {field} 建议填写非空字符串")


def probe_audio(path):
    info = torchaudio.info(path)
    duration = info.num_frames / max(info.sample_rate, 1)
    return {
        "sample_rate": info.sample_rate,
        "num_frames": info.num_frames,
        "num_channels": info.num_channels,
        "duration": duration,
    }


def check_audio_fields(line_no, record, expected_sr, errors, warnings):
    audio_paths = {"audio": record.get("audio"), "vocal": record.get("vocal"), "bgm": record.get("bgm")}
    probe_results = {}

    for field, path in audio_paths.items():
        if not path:
            continue
        if not os.path.exists(path):
            errors.append(f"第 {line_no} 行字段 {field} 路径不存在: {path}")
            continue
        try:
            probe_results[field] = probe_audio(path)
        except Exception as exc:
            errors.append(f"第 {line_no} 行字段 {field} 音频读取失败: {path} ({exc})")
            continue

        meta = probe_results[field]
        if expected_sr and meta["sample_rate"] != expected_sr:
            warnings.append(f"第 {line_no} 行字段 {field} 采样率为 {meta['sample_rate']}，期望 {expected_sr}")
        if meta["duration"] < 1.0:
            warnings.append(f"第 {line_no} 行字段 {field} 时长过短，仅 {meta['duration']:.2f}s")
        if meta["duration"] > 120.0:
            warnings.append(f"第 {line_no} 行字段 {field} 时长过长，为 {meta['duration']:.2f}s")

    if record.get("vocal") and not record.get("bgm"):
        warnings.append(f"第 {line_no} 行提供了 vocal，但未提供 bgm")
    if record.get("bgm") and not record.get("vocal"):
        warnings.append(f"第 {line_no} 行提供了 bgm，但未提供 vocal")

    if all(k in probe_results for k in ("audio", "vocal", "bgm")):
        base_dur = probe_results["audio"]["duration"]
        for field in ("vocal", "bgm"):
            diff = abs(probe_results[field]["duration"] - base_dur)
            if diff > 0.25:
                warnings.append(
                    f"第 {line_no} 行 {field} 与 audio 时长差异较大: {probe_results[field]['duration']:.2f}s vs {base_dur:.2f}s"
                )


def summarize(records):
    counter = Counter()
    has_vocal_bgm = 0
    for _, record in records:
        split = record.get("split", "unknown")
        counter[split] += 1
        if record.get("vocal") and record.get("bgm"):
            has_vocal_bgm += 1
    return counter, has_vocal_bgm


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jsonl", required=True, help="待检查的 jsonl 文件路径")
    parser.add_argument("--expected-sr", type=int, default=48000, help="期望采样率")
    parser.add_argument("--skip-audio-check", action="store_true", help="跳过音频存在性与元信息检查")
    args = parser.parse_args()

    records = read_jsonl(args.jsonl)
    errors = []
    warnings = []
    ids = []

    for line_no, record in records:
        check_text_fields(line_no, record, errors, warnings)
        if "id" in record and record["id"]:
            ids.append(record["id"])
        if not args.skip_audio_check:
            check_audio_fields(line_no, record, args.expected_sr, errors, warnings)

    dup_ids = [item for item, count in Counter(ids).items() if count > 1]
    for dup in dup_ids:
        errors.append(f"检测到重复 id: {dup}")

    split_counter, has_vocal_bgm = summarize(records)

    print(f"样本总数: {len(records)}")
    print(f"split 分布: {dict(split_counter)}")
    print(f"同时包含 vocal/bgm 的样本数: {has_vocal_bgm}")
    print(f"错误数: {len(errors)}")
    print(f"警告数: {len(warnings)}")

    if warnings:
        print("\n[Warnings]")
        for item in warnings:
            print("-", item)

    if errors:
        print("\n[Errors]")
        for item in errors:
            print("-", item)
        raise SystemExit(1)

    print("\n数据检查通过。")


if __name__ == "__main__":
    main()
