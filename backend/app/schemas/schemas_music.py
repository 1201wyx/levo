from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime

class MusicGenerateRequest(BaseModel):
    prompt: str
    duration: Optional[int] = 30
    intensity: Optional[float] = 0.8

class MusicTaskResponse(BaseModel):
    status: str
    generation_id: Optional[int] = None
    vocal_url: Optional[str] = None
    accomp_url: Optional[str] = None

class EmotionAnalyzeRequest(BaseModel):
    generation_id: Optional[int] = None
    audio_url: Optional[str] = None

class EmotionAnalyzeResponse(BaseModel):
    emotion_label: str
    audio_url: str
    qwen_data: Dict[str, Any]

class MBTISummary(BaseModel):
    current_mbti: str
    description: str
    recent_trajectory: List[Dict[str, Any]]

class VisualizationInitResponse(BaseModel):
    base_color: str
    particle_speed_base: float
    vocal_url: str
    accomp_url: str


class GenerationHistoryItem(BaseModel):
    id: int
    task_id: str
    title: Optional[str] = None
    prompt_text: str
    task_status: str
    audio_url: Optional[str] = None
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    is_favorited: bool = False
    model_config = ConfigDict(from_attributes=True)


class AnalysisHistoryItem(BaseModel):
    id: int
    generation_id: Optional[int] = None
    audio_source_url: str
    emotion_label: str
    mood_tags: Optional[Any] = None
    descriptions: Optional[str] = None
    user_summary: Optional[str] = None
    rationale: Optional[str] = None
    dynamic_keywords: Optional[Any] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)
