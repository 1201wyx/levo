import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from typing import Optional

_backend_env = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
_root_env = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"))
load_dotenv(_backend_env, override=True)
load_dotenv(_root_env, override=True)

class Settings(BaseSettings):
    PROJECT_NAME: str = "Music Gen Emotion"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Auth
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-here-for-jwt-signing")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # Database
    # Default to SQLite for local development, can be overridden by env
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./music_gen.db")
    
    # Redis for Task Queue
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD", None)
    
    # File Storage
    STATIC_DIR: str = os.path.join(os.getcwd(), "generated_files")
    AUDIO_EXTENSIONS: list = [".wav", ".flac", ".mp3"]
    
    # Email Config (SMTP for QQ)
    MAIL_USERNAME: str = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD: str = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM: str = os.getenv("MAIL_FROM", "")
    MAIL_PORT: int = 465
    MAIL_SERVER: str = "smtp.qq.com"
    MAIL_STARTTLS: bool = False
    MAIL_SSL_TLS: bool = True
    
    # External APIs
    DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")

    # Agent LLM (OpenAI-compatible)
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "")
    LLM_TIMEOUT_SECONDS: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
    
    class Config:
        case_sensitive = True

settings = Settings()
