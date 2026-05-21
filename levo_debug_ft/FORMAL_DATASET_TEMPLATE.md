# LeVo 正式训练数据模板

这份说明用于把当前调试训练升级为正式训练。

## 推荐目录

```text
/root/autodl-tmp/SongGeneration/datasets/levo_ft/
├── train_formal.jsonl
├── val_formal.jsonl
└── audio/
    ├── song/
    ├── vocal/
    └── bgm/
```

## 最小字段

每条样本至少建议包含以下字段：

- `audio`：完整歌曲音频路径
- `text`：主描述文本
- `description`：风格/情绪标签摘要

示例：

```json
{"audio":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/song/000001.wav","text":"治愈风格钢琴纯音乐，夜晚氛围，轻微忧伤，旋律缓慢推进","description":"piano sad calm"}
```

## 推荐正式字段

为了后续从 `repeat` 三路 code 升级到真实三路，推荐使用以下字段：

- `audio`：完整歌曲音频
- `vocal`：人声 stem
- `bgm`：伴奏 stem
- `text`：自然语言描述
- `description`：风格/情绪标签摘要
- `id`：样本编号
- `split`：可选，标记 train/val

示例：

```json
{"id":"000001","split":"train","audio":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/song/000001.wav","vocal":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/vocal/000001.wav","bgm":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/bgm/000001.wav","text":"治愈风格钢琴纯音乐，夜晚氛围，轻微忧伤，旋律缓慢推进","description":"piano sad calm"}
{"id":"000002","split":"train","audio":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/song/000002.wav","vocal":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/vocal/000002.wav","bgm":"/root/autodl-tmp/SongGeneration/datasets/levo_ft/audio/bgm/000002.wav","text":"明亮积极的电子节奏音乐，适合晨跑，富有律动感和活力","description":"electronic happy energetic"}
```

## 文本编写建议

- `text` 写自然语言，面向模型理解
- `description` 写结构化标签，面向稳定控制
- 避免同一批数据里描述风格完全混乱

推荐格式：

- `text`：完整句子
- `description`：`风格 情绪 氛围`

例如：

- `text`: `中国风古筝旋律，带有回忆感和宁静感，适合夜晚聆听`
- `description`: `chinese nostalgic calm`

## 样本质量要求

- 采样率统一，建议 48000 Hz
- 声道统一，建议单声道或可自动转单声道
- 音频时长尽量一致，建议先控制在 20~40 秒
- 避免长静音、削波、爆音、损坏文件
- 如果提供 `vocal/bgm`，三者时长尽量对齐

## 当前训练阶段建议

第一阶段继续使用：

- `audio + text + description`

第二阶段再逐步切换到：

- `audio + vocal + bgm + text + description`

这样风险最低，且便于回滚到当前已跑通的稳定版/正式版训练脚本。
