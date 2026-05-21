from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class AnnouncementOut(BaseModel):
    id: int
    title: str
    content: str
    level: str
    pinned: bool
    is_active: bool
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class AnnouncementCreate(BaseModel):
    title: str = Field(..., max_length=120)
    content: str
    level: str = Field("info", max_length=16)
    pinned: bool = False
    is_active: bool = True
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    model_config = ConfigDict(extra="forbid")


class AnnouncementUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=120)
    content: Optional[str] = None
    level: Optional[str] = Field(None, max_length=16)
    pinned: Optional[bool] = None
    is_active: Optional[bool] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    model_config = ConfigDict(extra="forbid")


class SystemEventOut(BaseModel):
    id: int
    level: str
    source: str
    message: str
    detail: Optional[str] = None
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class AssetOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    source_type: str
    generation_id: Optional[int] = None
    analysis_id: Optional[int] = None
    file_url: str
    original_filename: Optional[str] = None
    title: str
    category: Optional[str] = None
    tags: Optional[Any] = None
    is_deleted: bool
    deleted_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class AssetUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=120)
    category: Optional[str] = Field(None, max_length=64)
    tags: Optional[Any] = None
    model_config = ConfigDict(extra="forbid")


class AssetBatchUpdate(BaseModel):
    asset_ids: list[int] = Field(..., min_length=1)
    category: Optional[str] = Field(None, max_length=64)
    is_deleted: Optional[bool] = None
    model_config = ConfigDict(extra="forbid")


class ModelManagementOut(BaseModel):
    id: int
    model_name: str
    model_type: str
    description: Optional[str] = None
    api_url: Optional[str] = None
    is_active: bool
    is_default: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class ModelManagementCreate(BaseModel):
    model_name: str = Field(..., max_length=120)
    model_type: str = Field(..., max_length=32)
    description: Optional[str] = None
    api_url: Optional[str] = Field(None, max_length=512)
    is_active: bool = True
    is_default: bool = False
    model_config = ConfigDict(extra="forbid")


class ModelManagementUpdate(BaseModel):
    model_name: Optional[str] = Field(None, max_length=120)
    model_type: Optional[str] = Field(None, max_length=32)
    description: Optional[str] = None
    api_url: Optional[str] = Field(None, max_length=512)
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    model_config = ConfigDict(extra="forbid")

