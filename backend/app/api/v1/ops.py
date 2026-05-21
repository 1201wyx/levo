from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.endpoints import get_current_user
from app.db.database import get_db
from app.models.models import EmotionAnalysis, MediaAsset, MusicGeneration, SystemAnnouncement, SystemEvent, User, ModelManagement
from app.schemas.schemas_ops import (
    AnnouncementCreate,
    AnnouncementOut,
    AnnouncementUpdate,
    AssetBatchUpdate,
    AssetOut,
    AssetUpdate,
    SystemEventOut,
    ModelManagementCreate,
    ModelManagementUpdate,
    ModelManagementOut,
)

router = APIRouter()


def _require_admin(current_user: User) -> None:
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin privileges required")


def _parse_pagination(skip: int, limit: int) -> tuple[int, int]:
    s = max(0, int(skip))
    l = max(1, min(200, int(limit)))
    return s, l


@router.get("/announcements", response_model=dict)
async def list_active_announcements(db: Session = Depends(get_db)):
    now = datetime.utcnow()
    q = (
        db.query(SystemAnnouncement)
        .filter(SystemAnnouncement.is_active == True)
        .filter((SystemAnnouncement.start_at.is_(None)) | (SystemAnnouncement.start_at <= now))
        .filter((SystemAnnouncement.end_at.is_(None)) | (SystemAnnouncement.end_at >= now))
        .order_by(SystemAnnouncement.pinned.desc(), SystemAnnouncement.created_at.desc())
    )
    items = q.limit(20).all()
    return {"items": [AnnouncementOut.model_validate(i).model_dump() for i in items]}


@router.get("/announcements/{announcement_id}", response_model=AnnouncementOut)
async def get_announcement(announcement_id: int, db: Session = Depends(get_db)):
    item = db.query(SystemAnnouncement).filter(SystemAnnouncement.id == int(announcement_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Announcement not found")
    return item


@router.get("/admin/announcements", response_model=dict)
async def admin_list_announcements(
    skip: int = 0,
    limit: int = 20,
    include_inactive: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skip, limit = _parse_pagination(skip, limit)
    q = db.query(SystemAnnouncement)
    if not include_inactive:
        q = q.filter(SystemAnnouncement.is_active == True)
    total = q.count()
    items = q.order_by(SystemAnnouncement.created_at.desc()).offset(skip).limit(limit).all()
    return {"total": total, "items": [AnnouncementOut.model_validate(i).model_dump() for i in items]}


@router.post("/admin/announcements", response_model=AnnouncementOut)
async def admin_create_announcement(
    payload: AnnouncementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    try:
        item = SystemAnnouncement(
            title=payload.title,
            content=payload.content,
            level=payload.level,
            pinned=payload.pinned,
            is_active=payload.is_active,
            start_at=payload.start_at,
            end_at=payload.end_at,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to create announcement")


@router.put("/admin/announcements/{announcement_id}", response_model=AnnouncementOut)
async def admin_update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(SystemAnnouncement).filter(SystemAnnouncement.id == int(announcement_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Announcement not found")
    try:
        data = payload.model_dump(exclude_unset=True)
        for k, v in data.items():
            setattr(item, k, v)
        db.add(item)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to update announcement")


@router.delete("/admin/announcements/{announcement_id}", response_model=dict)
async def admin_delete_announcement(
    announcement_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(SystemAnnouncement).filter(SystemAnnouncement.id == int(announcement_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Announcement not found")
    try:
        db.delete(item)
        db.commit()
        return {"status": "success"}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to delete announcement")


@router.get("/admin/system/events", response_model=dict)
async def admin_list_system_events(
    skip: int = 0,
    limit: int = 50,
    unresolved_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skip, limit = _parse_pagination(skip, limit)
    q = db.query(SystemEvent)
    if unresolved_only:
        q = q.filter(SystemEvent.is_resolved == False)
    total = q.count()
    items = q.order_by(SystemEvent.created_at.desc()).offset(skip).limit(limit).all()
    return {"total": total, "items": [SystemEventOut.model_validate(i).model_dump() for i in items]}


@router.put("/admin/system/events/{event_id}/resolve", response_model=dict)
async def admin_resolve_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(SystemEvent).filter(SystemEvent.id == int(event_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Event not found")
    try:
        item.is_resolved = True
        item.resolved_at = datetime.utcnow()
        db.add(item)
        db.commit()
        return {"status": "success"}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to resolve event")


@router.get("/admin/assets", response_model=dict)
async def admin_list_assets(
    skip: int = 0,
    limit: int = 20,
    q: str | None = None,
    category: str | None = None,
    source_type: str | None = None,
    include_deleted: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skip, limit = _parse_pagination(skip, limit)
    query = db.query(MediaAsset)
    if not include_deleted:
        query = query.filter(MediaAsset.is_deleted == False)
    if category:
        query = query.filter(MediaAsset.category == category)
    if source_type:
        query = query.filter(MediaAsset.source_type == source_type)
    if q:
        like = f"%{q}%"
        query = query.filter((MediaAsset.title.like(like)) | (MediaAsset.file_url.like(like)))

    total = query.count()
    items = query.order_by(MediaAsset.created_at.desc()).offset(skip).limit(limit).all()
    return {"total": total, "items": [AssetOut.model_validate(i).model_dump() for i in items]}


@router.post("/admin/assets/sync", response_model=dict)
async def admin_sync_assets(
    limit: int = 500,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    limit = max(1, min(5000, int(limit)))
    created = 0
    scanned = 0

    try:
        gens = (
            db.query(MusicGeneration)
            .filter(MusicGeneration.audio_url.isnot(None))
            .order_by(MusicGeneration.id.desc())
            .limit(limit)
            .all()
        )
        for g in gens:
            scanned += 1
            if not g.audio_url:
                continue
            exists = db.query(MediaAsset).filter(MediaAsset.file_url == g.audio_url).first()
            if exists:
                continue
            asset = MediaAsset(
                user_id=g.user_id,
                source_type="generation",
                generation_id=g.id,
                analysis_id=None,
                file_url=g.audio_url,
                original_filename=None,
                title=f"生成作品 #{g.id}",
                category=None,
                tags=None,
            )
            db.add(asset)
            created += 1

        analyses = (
            db.query(EmotionAnalysis)
            .order_by(EmotionAnalysis.id.desc())
            .limit(limit)
            .all()
        )
        for a in analyses:
            scanned += 1
            exists = db.query(MediaAsset).filter(MediaAsset.file_url == a.audio_source_url).first()
            if exists:
                if exists.analysis_id is None:
                    exists.analysis_id = a.id
                    db.add(exists)
                continue
            asset = MediaAsset(
                user_id=a.user_id,
                source_type="generation" if a.generation_id else "upload",
                generation_id=a.generation_id,
                analysis_id=a.id,
                file_url=a.audio_source_url,
                original_filename=None,
                title=f"分析音频 #{a.id}",
                category=None,
                tags=None,
            )
            db.add(asset)
            created += 1

        db.commit()
        return {"status": "success", "scanned": scanned, "created": created}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to sync assets")


@router.put("/admin/assets/{asset_id}", response_model=AssetOut)
async def admin_update_asset(
    asset_id: int,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(MediaAsset).filter(MediaAsset.id == int(asset_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Asset not found")
    try:
        data = payload.model_dump(exclude_unset=True)
        for k, v in data.items():
            setattr(item, k, v)
        db.add(item)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to update asset")


@router.post("/admin/assets/batch/update", response_model=dict)
async def admin_batch_update_assets(
    payload: AssetBatchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    try:
        items = db.query(MediaAsset).filter(MediaAsset.id.in_(payload.asset_ids)).all()
        if not items:
            raise HTTPException(status_code=404, detail="Assets not found")
        for item in items:
            if payload.category is not None:
                item.category = payload.category
            if payload.is_deleted is not None:
                item.is_deleted = payload.is_deleted
                item.deleted_at = datetime.utcnow() if payload.is_deleted else None
            db.add(item)
        db.commit()
        return {"status": "success", "updated": len(items)}
    except HTTPException:
        raise
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to batch update assets")


@router.delete("/admin/assets/{asset_id}", response_model=dict)
async def admin_delete_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(MediaAsset).filter(MediaAsset.id == int(asset_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Asset not found")
    try:
        item.is_deleted = True
        item.deleted_at = datetime.utcnow()
        db.add(item)
        db.commit()
        return {"status": "success"}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to delete asset")


@router.put("/admin/assets/{asset_id}/restore", response_model=dict)
async def admin_restore_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(MediaAsset).filter(MediaAsset.id == int(asset_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Asset not found")
    try:
        item.is_deleted = False
        item.deleted_at = None
        db.add(item)
        db.commit()
        return {"status": "success"}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to restore asset")


# --- Models Management ---

@router.get("/admin/models", response_model=dict)
async def admin_list_models(
    skip: int = 0,
    limit: int = 50,
    model_type: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skip, limit = _parse_pagination(skip, limit)
    q = db.query(ModelManagement)
    if model_type:
        q = q.filter(ModelManagement.model_type == model_type)
    total = q.count()
    items = q.order_by(ModelManagement.created_at.desc()).offset(skip).limit(limit).all()
    return {"total": total, "items": [ModelManagementOut.model_validate(i).model_dump() for i in items]}


@router.post("/admin/models", response_model=ModelManagementOut)
async def admin_create_model(
    payload: ModelManagementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    try:
        # If this is set to default, unset other defaults of the same type
        if payload.is_default:
            db.query(ModelManagement).filter(
                ModelManagement.model_type == payload.model_type,
                ModelManagement.is_default == True
            ).update({"is_default": False})

        item = ModelManagement(
            model_name=payload.model_name,
            model_type=payload.model_type,
            description=payload.description,
            api_url=payload.api_url,
            is_active=payload.is_active,
            is_default=payload.is_default,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to create model")


@router.put("/admin/models/{model_id}", response_model=ModelManagementOut)
async def admin_update_model(
    model_id: int,
    payload: ModelManagementUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(ModelManagement).filter(ModelManagement.id == int(model_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Model not found")
    try:
        data = payload.model_dump(exclude_unset=True)
        
        # Handle default switching logic
        if data.get("is_default") is True:
            model_type = data.get("model_type", item.model_type)
            db.query(ModelManagement).filter(
                ModelManagement.model_type == model_type,
                ModelManagement.is_default == True,
                ModelManagement.id != item.id
            ).update({"is_default": False})

        for k, v in data.items():
            setattr(item, k, v)
        db.add(item)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to update model")


@router.delete("/admin/models/{model_id}", response_model=dict)
async def admin_delete_model(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    item = db.query(ModelManagement).filter(ModelManagement.id == int(model_id)).first()
    if not item:
        raise HTTPException(status_code=404, detail="Model not found")
    try:
        db.delete(item)
        db.commit()
        return {"status": "success"}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to delete model")
