from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "sys_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    mbti_type: Mapped[str] = mapped_column(String(4), nullable=False, default="未知")
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    bio: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    birthday: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    zodiac: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    mbti_reports: Mapped[list[UserMBTIReport]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    generations: Mapped[list[MusicGeneration]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    analyses: Mapped[list[EmotionAnalysis]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    favorites: Mapped[list[UserFavorite]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserMBTIReport(Base):
    __tablename__ = "user_mbti_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)
    report_cycle: Mapped[str] = mapped_column(String(32), nullable=False)
    calculated_mbti: Mapped[str] = mapped_column(String(4), nullable=False)
    emotion_trajectory: Mapped[Any] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped[User] = relationship(back_populates="mbti_reports")

    @property
    def report_week(self) -> str:
        return self.report_cycle

    @report_week.setter
    def report_week(self, value: str) -> None:
        self.report_cycle = value


class MusicGeneration(Base):
    __tablename__ = "music_generations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)

    target_valence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    target_arousal: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    audio_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    task_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship(back_populates="generations")
    emotion_analyses: Mapped[list[EmotionAnalysis]] = relationship(back_populates="generation")
    favorites: Mapped[list[UserFavorite]] = relationship(back_populates="generation")

    @property
    def vocal_url(self) -> Optional[str]:
        return self.audio_url

    @vocal_url.setter
    def vocal_url(self, value: Optional[str]) -> None:
        self.audio_url = value

    @property
    def accomp_url(self) -> Optional[str]:
        return self.audio_url

    @accomp_url.setter
    def accomp_url(self, value: Optional[str]) -> None:
        self.audio_url = value

    @validates("task_status")
    def _coerce_task_status(self, _key: str, value: Any) -> str:
        if isinstance(value, int):
            mapping = {0: "pending", 1: "processing", 2: "completed", 3: "failed"}
            return mapping.get(value, str(value))
        if value is None:
            return "pending"
        return str(value)


class EmotionAnalysis(Base):
    __tablename__ = "emotion_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)
    generation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("music_generations.id"), nullable=True, index=True)

    audio_source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    valence_score: Mapped[float] = mapped_column(Float, nullable=False)
    arousal_score: Mapped[float] = mapped_column(Float, nullable=False)
    emotion_label: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped[User] = relationship(back_populates="analyses")
    generation: Mapped[Optional[MusicGeneration]] = relationship(back_populates="emotion_analyses")


class EmotionAnalysisMeta(Base):
    __tablename__ = "emotion_analysis_meta"

    analysis_id: Mapped[int] = mapped_column(ForeignKey("emotion_analyses.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)

    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    mood_tags: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    descriptions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dynamic_keywords: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    raw_qwen_data: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship()
    analysis: Mapped[EmotionAnalysis] = relationship()


class EmotionFeedback(Base):
    __tablename__ = "emotion_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("emotion_analyses.id"), nullable=False, index=True)

    is_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    selected_mood_tags: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    selected_descriptions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped[User] = relationship()
    analysis: Mapped[EmotionAnalysis] = relationship()


class StyleTag(Base):
    __tablename__ = "style_tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tag_name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    weight: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class UserFavorite(Base):
    __tablename__ = "user_favorites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)
    generation_id: Mapped[int] = mapped_column(ForeignKey("music_generations.id"), nullable=False, index=True)
    remark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped[User] = relationship(back_populates="favorites")
    generation: Mapped[MusicGeneration] = relationship(back_populates="favorites")


class SystemAnnouncement(Base):
    __tablename__ = "system_announcements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False, server_default=text("'info'"))
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    start_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class SystemEvent(Base):
    __tablename__ = "system_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(16), nullable=False, server_default=text("'error'"))
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class MediaAsset(Base):
    __tablename__ = "media_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sys_users.id"), nullable=True, index=True)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    generation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("music_generations.id"), nullable=True, index=True)
    analysis_id: Mapped[Optional[int]] = mapped_column(ForeignKey("emotion_analyses.id"), nullable=True, index=True)

    file_url: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False, server_default=text("''"))
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tags: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    user: Mapped[Optional[User]] = relationship()
    generation: Mapped[Optional[MusicGeneration]] = relationship()
    analysis: Mapped[Optional[EmotionAnalysis]] = relationship()


class AdminAccount(Base):
    __tablename__ = "sys_admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, unique=True, index=True)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False, server_default=text("'admin'"))
    permissions: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped[User] = relationship()


class ModelManagement(Base):
    __tablename__ = "sys_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_type: Mapped[str] = mapped_column(String(32), nullable=False) # 'generation' or 'recognition'
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    api_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class AgentChatMessage(Base):
    __tablename__ = "agent_chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), index=True)

    user: Mapped[User] = relationship()


class AgentChatSession(Base):
    __tablename__ = "agent_chat_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("sys_users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False, server_default=text("'新对话'"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), index=True)

    user: Mapped[User] = relationship()
