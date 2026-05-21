# Gemma 歌词格式稳定化：样例驱动（SFT 数据集）

本目录提供一个“样例驱动”的训练数据准备脚本，用于把你已有的 LeVo 标注样例（`gt_lyric + descriptions`）转换成可用于聊天式 SFT 的 `messages` 格式 JSONL。

## 1) 输入数据

- `levo_debug_ft/test100_v2_sg_des.jsonl`
  - 每行包含：`descriptions` 与 `gt_lyric`（分号结构串）
- `levo_debug_ft/{genre,instrument,emotion,gender}.txt`
  - descriptions 的四类词表

## 2) 生成训练集

在项目根目录执行：

```powershell
conda run -n graduationDesign python deploy\gemma_sft\prepare_dataset.py --project_root d:\graduationDesign
```

输出：

- `deploy/gemma_sft/train_messages.jsonl`

## 3) 如何用于训练

训练 Gemma 的方式取决于你当前的部署形态：

- 如果你用的是 Ollama（11434），它通常不直接在本机提供 SFT 训练。
- 推荐在 AutoDL（Linux + GPU）用 `transformers + peft` 做 LoRA SFT，训练完成后再部署为服务。

你只需要保证训练脚本读取 `train_messages.jsonl`，按 `messages`（system/user/assistant）做 SFT 即可。

## 4) 不训练也能稳定（已在后端实现）

项目里已经实现了“后端校验 + 自动重试 + descriptions 词表归一化”，即使不训练也能让输出稳定符合 LeVo 规范：

- 后端会拒绝非 JSON、非分号结构串、缺少 `[verse]/[chorus]`、或英文占比过高的歌词输出，并自动让模型重写。
- descriptions 会被归一化到四类词表（genre/instrument/emotion/gender）。

