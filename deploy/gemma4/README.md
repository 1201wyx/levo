# Gemma 4 部署与项目联动

Gemma 4 是 Google DeepMind 发布的开源权重模型家族（Apache 2.0），包含多模态能力。[参考](https://ai.google.dev/gemma/docs/core/model_card_4)

本项目的联动方式是：

- 在服务器上启动一个大模型推理服务（推荐 Ollama 或 vLLM）
- 后端通过 `LLM_BASE_URL/LLM_MODEL/LLM_API_KEY` 调用该服务
- 前端通过“智能体”页面与后端交互，智能体在需要时自动触发远程 LeVo 音乐生成

## 1) 后端配置

在 `backend/.env` 或根目录 `.env` 添加：

```env
LLM_BASE_URL=http://127.0.0.1:11434
LLM_MODEL=gemma4:latest
LLM_API_KEY=
LLM_TIMEOUT_SECONDS=60
```

说明：

- `LLM_BASE_URL` 推荐提供 OpenAI 兼容的 `/v1/chat/completions`；如果是 Ollama 也可直接填 11434（后端会自动 fallback 到 `/api/chat`）
- `LLM_API_KEY` 如果你的推理服务不需要鉴权可留空

## 2) Ollama 启动示例（推荐）

安装 Ollama 后启动服务：

```bash
ollama serve
```

验证模型与服务：

```bash
curl http://127.0.0.1:11434/api/tags
```

如果后端不在同一台机器上，需要开放监听地址：

```bash
export OLLAMA_HOST=0.0.0.0:11434
ollama serve
```

然后把后端的 `LLM_BASE_URL` 设置成服务器可访问地址，例如：

```env
LLM_BASE_URL=http://<server-ip>:11434
LLM_MODEL=gemma4:latest
```

## 3) vLLM 启动示例

在服务器准备好权重后（可通过 HF/镜像/离线拷贝），推荐用 vLLM 的 OpenAI server：

```bash
python -m vllm.entrypoints.openai.api_server \
  --host 0.0.0.0 --port 8001 \
  --model google/gemma-4-it \
  --served-model-name google/gemma-4-it
```

如果你的环境无法直接访问 Hugging Face，请先离线下载权重并指定本地路径：

```bash
python -m vllm.entrypoints.openai.api_server \
  --host 0.0.0.0 --port 8001 \
  --model /path/to/gemma4
```

## 4) 项目联动

- 后端新增接口：`POST /api/v1/agent/chat`
- 前端新增页面：`/agent`（导航栏“智能体”）

当用户输入“写一首摇滚/生成音乐”等意图时，后端会创建远程生成任务并返回 `task_id`，前端自动轮询拿到 `audio_url`。
