# SongGeneration 远端推理服务（AutoDL / Linux）

## 1) 放置文件

- 将本目录的 `api_server.py` 放到服务器的 SongGeneration 项目目录（与 `generate.sh` 同级）。

## 2) 启动服务（6006）

```bash
cd /root/autodl-tmp/SongGeneration
pkill -f "uvicorn api_server:app" || true
nohup python -m uvicorn api_server:app --host 0.0.0.0 --port 6006 > api_6006.out 2>&1 &
tail -f api_6006.out
```

## 3) 支持的请求字段

- 必填（JSON 或 form）：`lyrics`, `description`
- 可选：`style`, `auto_prompt_audio_type`, `generate_type`, `use_flash_attn`, `low_mem`, `use_lora`, `lora_dir`, `lora_scale`
- 参考音频：
  - form 上传：`prompt_audio_file`（上传后优先生效，自动忽略 `auto_prompt_audio_type`）
  - 或直接传：`prompt_audio_path`（服务器本地路径）

## 4) 生成类型（generate_type）

- `mixed` / `vocal` / `bgm` / `separate`

## 5) 安全配置（可选）

生产环境建议设置 API Key 鉴权，在启动前添加环境变量：

```bash
export REMOTE_API_KEY="your-secure-api-key"
export REMOTE_API_KEY_HEADER="X-API-Key"
nohup python -m uvicorn api_server:app --host 0.0.0.0 --port 6006 > api_6006.out 2>&1 &
```

客户端调用时携带：
```bash
curl -X POST http://server:6006/generate_music \
  -H "X-API-Key: your-secure-api-key" \
  -H "Content-Type: application/json" \
  -d '{"lyrics":"...", "description":"..."}'
```

开发环境可留空 `REMOTE_API_KEY` 关闭鉴权（仅限内网使用）。

## 6) 应用现代工具说明

本项目在部署与服务化过程中应用了以下现代工程工具：

- **FastAPI**：自动 API 文档生成（Swagger/Redoc）、请求参数校验、异步请求支持
- **pytest**：自动化单元测试与集成测试（`backend/tests/` 目录）
- **GitHub Actions**：CI/CD 流水线，代码提交时自动运行测试与代码质量检查
- **Ruff**：Python 代码风格检查与自动格式化
- **HMAC API Key 鉴权**：安全验证远程服务调用身份
- **环境变量配置**：通过 `.env` 文件集中管理各模块开关与参数

