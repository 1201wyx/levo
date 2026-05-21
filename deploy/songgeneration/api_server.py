import os
import uuid
import json
import asyncio
import glob
import signal
import subprocess
import hmac
from typing import Optional, Any

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials


app = FastAPI(
    title="LeVo Music Remote Generator",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── Security ──────────────────────────────────────────────────────────
API_KEY = (os.getenv("REMOTE_API_KEY") or "").strip()
API_KEY_HEADER = (os.getenv("REMOTE_API_KEY_HEADER") or "X-API-Key").strip()

security_scheme = HTTPBearer(auto_error=False)


def verify_api_key(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme)):
    """
    API Key authentication via Bearer token or X-API-Key header.
    If REMOTE_API_KEY is not set, authentication is disabled (development mode).
    """
    if not API_KEY:
        # No API key configured - allow access (dev mode)
        return True

    # Check Bearer token first
    if credentials and credentials.scheme.lower() == "bearer":
        provided_key = credentials.credentials
    else:
        # We need request to check headers; handled via middleware below
        provided_key = ""

    return True  # Validation is done via middleware


@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    """Validate API key on all endpoints except health/documentation."""
    path = request.url.path

    # Skip auth for docs and health check
    if path in ("/", "/docs", "/redoc", "/openapi.json", "/health"):
        return await call_next(request)

    if not API_KEY:
        # No key configured - allow all
        return await call_next(request)

    # Check API key from header or Bearer token
    provided = request.headers.get(API_KEY_HEADER, "")
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        provided = provided or auth_header[7:]

    if not hmac.compare_digest(provided.strip(), API_KEY):
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing API key"},
        )

    return await call_next(request)

def _load_lora_dir_map() -> dict[str, str]:
    raw = (os.getenv("LORA_DIR_MAP_JSON") or "").strip()
    if raw:
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                out: dict[str, str] = {}
                for k, v in obj.items():
                    ks = str(k).strip().lower()
                    vs = str(v).strip()
                    if ks and vs:
                        out[ks] = vs
                if out:
                    return out
        except Exception:
            pass
    return {
        "rock": "/root/autodl-tmp/SongGeneration/debug_ft/runs/20260420/outputs_v3/best_adapter",
    }


LORA_DIR_MAP = _load_lora_dir_map()
LORA_ALLOW_ARBITRARY_DIR = (os.getenv("LORA_ALLOW_ARBITRARY_DIR") or "").strip().lower() in {"1", "true", "yes", "on"}
LORA_DEFAULT_SCALE = float(os.getenv("LORA_DEFAULT_SCALE", "0.1") or "0.1")
LORA_SCALE_MIN = float(os.getenv("LORA_SCALE_MIN", "0.0") or "0.0")
LORA_SCALE_MAX = float(os.getenv("LORA_SCALE_MAX", "1.0") or "1.0")

AUTO_PROMPT_ALLOWED = {
    "Pop", "Latin", "Rock", "Electronic", "Metal", "Country", "R&B/Soul",
    "Ballad", "Jazz", "World", "Hip-Hop", "Funk", "Soundtrack", "Auto"
}

GENERATE_TYPE_ALLOWED = {"mixed", "vocal", "bgm", "separate"}

running_processes: dict[str, subprocess.Popen] = {}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _as_bool(v: Any) -> Optional[bool]:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in {"1", "true", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "no", "n", "off"}:
        return False
    return None


def _safe_str(v: Any) -> str:
    return str(v).strip() if v is not None else ""


def _clamp(v: float, lo: float, hi: float) -> float:
    if hi < lo:
        lo, hi = hi, lo
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def _pick_ext(filename: str, content_type: str) -> str:
    name = (filename or "").lower()
    for ext in (".wav", ".mp3", ".flac", ".ogg"):
        if name.endswith(ext):
            return ext
    ct = (content_type or "").lower()
    if "wav" in ct:
        return ".wav"
    if "mpeg" in ct or "mp3" in ct:
        return ".mp3"
    if "flac" in ct:
        return ".flac"
    if "ogg" in ct:
        return ".ogg"
    return ".wav"


@app.post("/generate_music")
async def generate_music(request: Request):
    content_type = (request.headers.get("content-type") or "").lower()
    payload: dict[str, Any] = {}
    prompt_audio_upload = None

    if content_type.startswith("application/json"):
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON")
    else:
        form = await request.form()
        payload = dict(form)
        prompt_audio_upload = form.get("prompt_audio_file")

    lyrics = _safe_str(payload.get("lyrics"))
    description = _safe_str(payload.get("description"))
    style = _safe_str(payload.get("style")) or _safe_str(description.split("；", 1)[0].split(";", 1)[0])
    auto_prompt_audio_type = _safe_str(payload.get("auto_prompt_audio_type"))
    prompt_audio_path = _safe_str(payload.get("prompt_audio_path"))
    lora_dir_in = _safe_str(payload.get("lora_dir"))
    use_lora = _as_bool(payload.get("use_lora"))

    generate_type = _safe_str(payload.get("generate_type")).lower()
    generate_type = generate_type if generate_type in GENERATE_TYPE_ALLOWED else "mixed"
    use_flash_attn = _as_bool(payload.get("use_flash_attn"))
    low_mem = _as_bool(payload.get("low_mem"))

    lora_scale_raw = payload.get("lora_scale")
    lora_scale: Optional[float] = None
    if lora_scale_raw is not None and str(lora_scale_raw).strip() != "":
        try:
            lora_scale = float(lora_scale_raw)
        except Exception:
            lora_scale = None

    task_id = _safe_str(request.query_params.get("task_id")) or str(uuid.uuid4())[:8]
    current_dir = os.path.dirname(os.path.abspath(__file__))
    sample_dir = os.path.join(current_dir, "sample")
    os.makedirs(sample_dir, exist_ok=True)
    input_jsonl = os.path.join(sample_dir, f"task_{task_id}.jsonl")
    output_dir = os.path.join(sample_dir, f"output_{task_id}")
    os.makedirs(output_dir, exist_ok=True)
    model_dir = "songgeneration_base"

    if prompt_audio_upload is not None:
        ext = _pick_ext(getattr(prompt_audio_upload, "filename", "") or "", getattr(prompt_audio_upload, "content_type", "") or "")
        saved = os.path.join(sample_dir, f"prompt_audio_{task_id}{ext}")
        data = await prompt_audio_upload.read()
        if not data:
            raise HTTPException(status_code=400, detail="Empty prompt_audio_file")
        with open(saved, "wb") as f:
            f.write(data)
        prompt_audio_path = saved
        auto_prompt_audio_type = ""

    if prompt_audio_path:
        task_data = {
            "idx": task_id,
            "gt_lyric": lyrics,
            "descriptions": description,
            "prompt_audio_path": prompt_audio_path,
        }
    else:
        apt = auto_prompt_audio_type or "Auto"
        apt = apt.strip()
        if apt not in AUTO_PROMPT_ALLOWED:
            apt = "Auto"
        task_data = {
            "idx": task_id,
            "gt_lyric": lyrics,
            "descriptions": description,
            "auto_prompt_audio_type": apt,
        }

    task_data["generate_type"] = generate_type

    with open(input_jsonl, "w", encoding="utf-8") as f:
        f.write(json.dumps(task_data, ensure_ascii=False) + "\n")

    style_lower = style.lower() if style else ""
    resolved_lora_dir = None
    resolved_lora_key = ""
    if use_lora is False:
        resolved_lora_dir = None
    elif lora_dir_in:
        key = lora_dir_in.strip().lower()
        if key in LORA_DIR_MAP:
            resolved_lora_dir = LORA_DIR_MAP.get(key)
            resolved_lora_key = key
        elif LORA_ALLOW_ARBITRARY_DIR:
            resolved_lora_dir = lora_dir_in
            resolved_lora_key = key
        else:
            raise HTTPException(status_code=400, detail="Invalid lora_dir (not allowed)")
    elif ("摇滚" in style) or ("rock" in style_lower):
        resolved_lora_dir = LORA_DIR_MAP.get("rock")
        resolved_lora_key = "rock"

    resolved_lora_scale = None
    if resolved_lora_dir:
        scale = lora_scale if lora_scale is not None else LORA_DEFAULT_SCALE
        scale = _clamp(float(scale), LORA_SCALE_MIN, LORA_SCALE_MAX)
        resolved_lora_scale = scale
        if not os.path.exists(resolved_lora_dir):
            raise HTTPException(status_code=400, detail="Resolved lora_dir not found on server")
        task_data["use_lora"] = True
        task_data["lora_dir"] = resolved_lora_key or resolved_lora_dir
        task_data["lora_scale"] = scale
        with open(input_jsonl, "w", encoding="utf-8") as f:
            f.write(json.dumps(task_data, ensure_ascii=False) + "\n")

    env = os.environ.copy()
    env["PYTHONPATH"] = f"{env.get('PYTHONPATH', '')}:{current_dir}:{current_dir}/third_party"

    cmd = ["bash", "generate.sh", model_dir, input_jsonl, output_dir, "--generate_type", generate_type]
    if use_flash_attn:
        cmd.append("--use_flash_attn")
    if low_mem:
        cmd.append("--low_mem")
    if resolved_lora_dir:
        cmd += ["--lora_dir", resolved_lora_dir, "--lora_scale", str(resolved_lora_scale)]

    log_path = os.path.join(sample_dir, f"task_{task_id}.log")
    with open(log_path, "w", encoding="utf-8") as log_f:
        process = subprocess.Popen(
            cmd,
            cwd=current_dir,
            env=env,
            preexec_fn=os.setsid,
            stdout=log_f,
            stderr=subprocess.STDOUT,
        )
    running_processes[task_id] = process

    try:
        while process.poll() is None:
            await asyncio.sleep(1)
        if process.returncode != 0:
            if process.returncode in {-9, -15, 137, 143}:
                raise HTTPException(status_code=499, detail="Canceled")
            raise HTTPException(status_code=500, detail=f"Model exited: {process.returncode}, log: {log_path}")
    finally:
        if task_id in running_processes:
            del running_processes[task_id]

    audio_files: list[str] = []
    for ext in ["**/*.flac", "**/*.wav", "**/*.mp3", "**/*.ogg"]:
        audio_files.extend(glob.glob(os.path.join(output_dir, ext), recursive=True))
    audio_files = sorted(audio_files)
    if not audio_files:
        raise HTTPException(status_code=500, detail=f"No audio found. log: {log_path}")

    final_audio = audio_files[0]
    if final_audio.endswith(".flac"):
        mime_type = "audio/flac"
    elif final_audio.endswith(".mp3"):
        mime_type = "audio/mpeg"
    elif final_audio.endswith(".ogg"):
        mime_type = "audio/ogg"
    else:
        mime_type = "audio/wav"
    resp = FileResponse(
        path=final_audio,
        media_type=mime_type,
        filename=f"levo_music_{task_id}{os.path.splitext(final_audio)[1]}",
    )
    resp.headers["X-LeVo-Task-Id"] = task_id
    if resolved_lora_dir:
        resp.headers["X-LeVo-LoRA-Dir"] = resolved_lora_key or resolved_lora_dir
        resp.headers["X-LeVo-LoRA-Scale"] = str(resolved_lora_scale)
    return resp


@app.post("/cancel_music/{task_id}")
async def cancel_music(task_id: str):
    process = running_processes.get(task_id)
    if not process:
        return {"status": "not_found", "message": "任务不存在或已完成"}
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"取消失败: {str(e)}")
    finally:
        if task_id in running_processes:
            del running_processes[task_id]
    return {"status": "success", "message": f"任务 {task_id} 已取消"}
