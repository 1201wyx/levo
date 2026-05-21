# LeVo Music 启动指南（本地前后端 + 远端模型）

本项目默认：本地跑前端 + 本地跑后端；模型（Gemma/Ollama）与音乐生成服务（6006）跑在服务器上，通过 SSH 端口转发给本地后端调用。

## 0) 依赖与端口

- Node.js：用于前端（Vite）
- Python/Conda：用于后端（FastAPI）
- 本地端口
  - 前端：5173（如被占用会自动换到 5174）
  - 后端：8000
  - Gemma/Ollama 转发：11434（或 11435）
  - 远端音乐生成 API 转发：建议用 6007（远端仍是 6006）

## 1) 远端服务（服务器上）

### 1.1 启动 Ollama（Gemma）

在服务器执行：

```bash
pkill -f "ollama serve" || true
nohup env OLLAMA_HOST=0.0.0.0:11434 ollama serve > /root/ollama_server.log 2>&1 &
sleep 2
curl -sS http://127.0.0.1:11434/api/tags | head -c 800 && echo
```

确保能看到 `gemma4:latest`，否则：

```bash
ollama pull gemma4:latest
```

### 1.2 启动音乐生成 API（6006）

在服务器执行（项目目录以实际为准，这里以 AutoDL 常见路径为例）：

```bash
cd /root/autodl-tmp/SongGeneration
pkill -f "uvicorn api_server:app" || true
nohup /root/miniconda3/bin/python -m uvicorn api_server:app --host 0.0.0.0 --port 6006 > /root/songgen_api_6006.log 2>&1 &
sleep 2
curl -sS -o /dev/null -w "docs_http_code=%{http_code}\n" http://127.0.0.1:6006/docs
```

期望：`docs_http_code=200`

## 2) 本地端口转发（Windows 本机）

### 2.1 Gemma/Ollama（远端 11434 → 本地 11434）

```bash
ssh -p <服务器端口> -N -L 127.0.0.1:11434:127.0.0.1:11434 root@<服务器域名或IP>
```

验证：

```powershell
curl.exe http://127.0.0.1:11434/api/tags
```

### 2.2 音乐生成 API（远端 6006 → 本地 6007，推荐）

Windows 上本地监听 6006 可能会失败（`bind ... Permission denied`）。推荐用本地 6007：

```bash
ssh -p <服务器端口> -N -L 127.0.0.1:6007:127.0.0.1:6006 root@<服务器域名或IP>
```

验证：

```powershell
curl.exe -s -o NUL -w "remote_docs:%{http_code}\n" http://127.0.0.1:6007/docs
```

期望：`remote_docs:200`

## 3) 本地后端（FastAPI）

### 3.1 配置 .env

编辑 `backend/.env`（示例）：

```env
LLM_BASE_URL=http://127.0.0.1:11434
LLM_MODEL=gemma4:latest
LLM_TIMEOUT_SECONDS=120

REMOTE_GENERATE_URL=http://127.0.0.1:6007/generate_music
REMOTE_CANCEL_URL_TEMPLATE=http://127.0.0.1:6007/cancel_music/{task_id}
```

### 3.2 启动

```powershell
cd D:\graduationDesign\backend
D:\miniconda\envs\graduationDesign\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

验证：

```powershell
curl.exe http://127.0.0.1:8000/docs
curl.exe http://127.0.0.1:8000/api/v1/agent/status
```

期望：`/api/v1/agent/status` 返回 `reachable:true`

## 4) 本地前端（Vite）

```powershell
cd D:\graduationDesign\frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

打开：

- http://127.0.0.1:5173/ （若端口被占用，按终端提示打开 5174）

## 5) 常见问题

### 5.1 Gemma 显示“未连接”

- 检查本地转发：`curl.exe http://127.0.0.1:11434/api/tags`
- 检查后端：`curl.exe http://127.0.0.1:8000/api/v1/agent/status`

### 5.2 前端生成音乐报 WinError 10061（连接被拒绝）

- 说明本地 `REMOTE_GENERATE_URL` 指向的端口没有通
- 先验证：`curl.exe -s -o NUL -w "remote_docs:%{http_code}\n" http://127.0.0.1:6007/docs`

## 6) 应用现代工程工具

本项目的开发、测试与部署过程中，应用了以下现代工程工具以提升开发效率和解决方案的规范性。

**后端：** FastAPI（自动文档+参数校验）、SQLAlchemy + Alembic（ORM+迁移管理）、Redis（任务队列）、JWT + bcrypt（认证安全）、pytest（自动化测试）、Ruff（代码检查与格式化）、pre-commit（Git 提交钩子）、GitHub Actions（CI/CD 流水线）。

**前端：** Vue 3 + Vite（组件化开发）、Pinia（状态管理）、ECharts + Three.js（可视化）、Axios（HTTP 拦截器）、Tailwind CSS（响应式样式）、ESLint + Prettier（代码质量）。

**部署：** SSH 隧道（安全远程访问）、AutoDL（GPU 云平台）、Ollama/vLLM（LLM 推理部署）、环境变量配置管理、API Key HMAC 鉴权。

