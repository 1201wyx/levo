# 抒情（Ballad）LoRA 数据集收集与构建指南

目标：构建一套可直接用于 LeVo LoRA 微调的“流行抒情/治愈慢歌”数据集，流程与摇滚风一致，最终产出：

- `train_formal.jsonl`
- `val_formal.jsonl`
- `audio/song/*.wav`（可选：`audio/vocal/*.wav`、`audio/bgm/*.wav`）

## 1) 数据来源（合规优先）

优先使用以下来源之一：

- 你自己拥有版权/授权的音乐（最推荐）
- 可商用/可训练的开放许可音频（CC0/CC BY 等）

避免直接抓取未授权平台音源。

## 2) 推荐目录结构（服务器）

```text
/root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/
├── raw/                        # 原始音频（mp3/flac/wav...）
├── audio/
│   └── song/                   # 统一裁剪后的 wav（48kHz mono）
├── meta.jsonl                  # id/text/description
├── train_formal.jsonl
└── val_formal.jsonl
```

建议把抒情原始音频放到：

`/root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/raw/ballad/`

## 2.1) 从本地/已有音频目录“收集”到 raw（不抓未授权平台）

如果你已经有合法来源的音频（自有/授权/开放许可），可以先把它们集中拷贝到 `raw`：

```bash
python /root/autodl-tmp/SongGeneration/debug_ft/collect_audio_into_dataset.py \
  --in-dir /path/to/your_audio_dir \
  --out-raw-dir /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/raw/ballad \
  --min-sec 30
```

## 3) 裁剪与重采样（30–60s）

在服务器上执行（示例：每首随机截取 45s，输出 wav，48kHz 单声道）：

```bash
python /root/autodl-tmp/SongGeneration/debug_ft/prepare_audio_segments_ffmpeg.py \
  --in-dir  /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/raw \
  --out-dir /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/audio/song \
  --min-sec 30 --max-sec 60 --target-sec 45 --sample-rate 48000
```

## 4) 生成抒情 meta.jsonl（自动按目录归类）

把裁剪后的 `song` 目录按子目录区分风格（建议子目录名包含 `ballad`），例如：

```text
audio/song/ballad/xxx.wav
```

生成元数据：

```bash
python /root/autodl-tmp/SongGeneration/debug_ft/generate_meta_by_subdir.py \
  --song-dir  /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/audio/song \
  --out-meta  /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/meta.jsonl \
  --ballad-key ballad \
  --lang zh \
  --default-style unknown
```

你也可以后续手动编辑 `meta.jsonl`，把 `text/description` 写得更贴近“流行抒情”：

- `description` 建议保持稳定，例如：`ballad slow warm piano strings`
- `text` 用自然语言描述，突出节奏、配器、情绪氛围

## 5) 生成 train/val jsonl

```bash
python /root/autodl-tmp/SongGeneration/debug_ft/generate_formal_jsonl.py \
  --audio-root /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/audio \
  --meta-jsonl /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/meta.jsonl \
  --out-train  /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/train_formal.jsonl \
  --out-val    /root/autodl-tmp/SongGeneration/datasets/levo_ft_ballad/val_formal.jsonl \
  --val-ratio 0.1
```

## 6) 快速质检建议

- 听一下随机抽样 20 条，排除爆音、长静音、明显非抒情/电音过强的片段
- 保持相对统一的语言与演唱类型（尽量减少混杂变量）
- 第一轮先做“风格纯度”优先，数量可以先 200–800 段跑通再扩充
