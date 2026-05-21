import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
from app.core.config import settings
from app.api.v1 import endpoints, auth, profile, users, history, ops, agent
from app.db.database import engine
from app.models.models import Base

# Create DB tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

logger = logging.getLogger("uvicorn.error")


@app.middleware("http")
async def log_http_requests(request: Request, call_next):
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = getattr(response, "status_code", 500)
        return response
    except Exception:
        raise
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        query = request.url.query
        path = request.url.path + (f"?{query}" if query else "")
        logger.info("%s %s -> %s %.1fms", request.method, path, status_code, elapsed_ms)


@app.middleware("http")
async def add_static_cors_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        origin = request.headers.get("origin")
        response.headers["Access-Control-Allow-Origin"] = origin or "*"
        response.headers["Vary"] = "Origin"
    return response

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict to frontend domain
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for generated audio/visual assets
os.makedirs(settings.STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=settings.STATIC_DIR), name="static")

# Routers
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])
app.include_router(endpoints.router, prefix=f"{settings.API_V1_STR}", tags=["business"])
app.include_router(agent.router, prefix=f"{settings.API_V1_STR}", tags=["agent"])
app.include_router(profile.router, prefix=f"{settings.API_V1_STR}/profile", tags=["profile"])
app.include_router(users.router, prefix=f"{settings.API_V1_STR}", tags=["users"])
app.include_router(history.router, prefix=f"{settings.API_V1_STR}", tags=["history"])
app.include_router(ops.router, prefix=f"{settings.API_V1_STR}", tags=["ops"])

@app.get("/")
async def root():
    return {"message": "Welcome to Music Gen Emotion System API", "status": "running"}
