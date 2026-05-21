from fastapi import APIRouter, Depends, HTTPException, Body, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime
import os
import json
import zipfile
import tempfile

from app.api.v1.endpoints import get_current_user
from app.db.database import get_db
from app.models.models import EmotionAnalysis, EmotionAnalysisMeta, MusicGeneration, User, UserFavorite, MediaAsset
from app.schemas.schemas_music import GenerationHistoryItem
from app.core.config import settings

router = APIRouter()


def _parse_pagination(skip: int, limit: int) -> tuple[int, int]:
    s = max(0, int(skip))
    l = max(1, min(200, int(limit)))
    return s, l


def _static_path_from_url(url: str) -> str | None:
    u = (url or "").strip()
    if not u.startswith("/static/"):
        return None
    rel = u[len("/static/") :]
    base_abs = os.path.abspath(settings.STATIC_DIR)
    base_norm = os.path.normcase(base_abs)
    abs_path = os.path.abspath(os.path.join(base_abs, rel))
    norm_path = os.path.normcase(abs_path)
    try:
        if os.path.commonpath([base_norm, norm_path]) != base_norm:
            return None
    except Exception:
        return None
    return abs_path


def _delete_static_file(url: str) -> None:
    p = _static_path_from_url(url)
    if p and os.path.isfile(p):
        try:
            os.remove(p)
        except Exception:
            pass


def _safe_zip_name(value: str) -> str:
    name = (value or "").strip()
    if not name:
        return "audio"
    bad = '<>:"/\\|?*\n\r\t'
    for ch in bad:
        name = name.replace(ch, "_")
    name = name.strip(" .")
    return name[:80] or "audio"


def _build_zip_file(items: list[tuple[str, str]]) -> str:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    tmp_path = tmp.name
    tmp.close()
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path, arc_name in items:
            if not os.path.isfile(file_path):
                continue
            try:
                zf.write(file_path, arcname=arc_name)
            except Exception:
                continue
    return tmp_path


def _delete_generation_by_id(db: Session, user_id: int, generation_id: int) -> None:
    gen = db.query(MusicGeneration).filter(MusicGeneration.id == generation_id, MusicGeneration.user_id == user_id).first()
    if not gen:
        raise HTTPException(status_code=404, detail=f"Generation not found: {generation_id}")

    audio_to_delete = set()
    if gen.audio_url:
        audio_to_delete.add(gen.audio_url)

    favs = db.query(UserFavorite).filter(UserFavorite.user_id == user_id, UserFavorite.generation_id == generation_id).all()
    for f in favs:
        db.delete(f)

    analysis_rows = db.query(EmotionAnalysis).filter(EmotionAnalysis.user_id == user_id, EmotionAnalysis.generation_id == generation_id).all()
    analysis_ids = [a.id for a in analysis_rows]
    for a in analysis_rows:
        db.delete(a)

    if analysis_ids:
        analysis_assets = db.query(MediaAsset).filter(MediaAsset.user_id == user_id, MediaAsset.analysis_id.in_(analysis_ids)).all()
        for a in analysis_assets:
            if a.file_url and a.file_url != gen.audio_url:
                audio_to_delete.add(a.file_url)
            db.delete(a)

    gen_assets = db.query(MediaAsset).filter(MediaAsset.user_id == user_id, MediaAsset.generation_id == generation_id).all()
    for a in gen_assets:
        if a.file_url:
            audio_to_delete.add(a.file_url)
        db.delete(a)

    db.delete(gen)
    db.commit()

    for u in audio_to_delete:
        _delete_static_file(u)


def _delete_analysis_by_id(db: Session, user_id: int, analysis_id: int) -> None:
    ana = db.query(EmotionAnalysis).filter(EmotionAnalysis.id == analysis_id, EmotionAnalysis.user_id == user_id).first()
    if not ana:
        raise HTTPException(status_code=404, detail=f"Analysis not found: {analysis_id}")

    keep_url = None
    if ana.generation_id:
        gen = db.query(MusicGeneration).filter(MusicGeneration.id == ana.generation_id).first()
        keep_url = gen.audio_url if gen else None

    audio_to_delete = set()
    assets = db.query(MediaAsset).filter(MediaAsset.user_id == user_id, MediaAsset.analysis_id == analysis_id).all()
    for a in assets:
        if a.file_url and a.file_url != keep_url:
            audio_to_delete.add(a.file_url)
        db.delete(a)

    if ana.audio_source_url and ana.audio_source_url != keep_url:
        linked = db.query(MediaAsset).filter(MediaAsset.file_url == ana.audio_source_url).first()
        if linked is None:
            audio_to_delete.add(ana.audio_source_url)

    db.delete(ana)
    db.commit()

    for u in audio_to_delete:
        _delete_static_file(u)


@router.get("/history/generations", response_model=dict)
async def list_generation_history(
    skip: int = 0,
    limit: int = 20,
    only_favorites: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skip, limit = _parse_pagination(skip, limit)
    try:
        q = db.query(MusicGeneration).filter(MusicGeneration.user_id == current_user.id)
        
        if only_favorites:
            q = q.join(UserFavorite, UserFavorite.generation_id == MusicGeneration.id).filter(UserFavorite.user_id == current_user.id)

        total = q.count()
        items = (
            q.order_by(MusicGeneration.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        
        # 获取用户所有的收藏 generation_id
        favs = db.query(UserFavorite.generation_id).filter(UserFavorite.user_id == current_user.id).all()
        fav_set = {f[0] for f in favs}
        gen_ids = [i.id for i in items]
        asset_rows = (
            db.query(MediaAsset.generation_id, MediaAsset.title)
            .filter(MediaAsset.user_id == current_user.id)
            .filter(MediaAsset.source_type == "generation")
            .filter(MediaAsset.generation_id.in_(gen_ids if gen_ids else [-1]))
            .all()
        )
        title_map = {int(row[0]): row[1] for row in asset_rows if row[0] is not None}
        
        result_items = []
        for i in items:
            item_dict = GenerationHistoryItem.model_validate(i).model_dump()
            item_dict["is_favorited"] = i.id in fav_set
            item_dict["title"] = title_map.get(int(i.id)) or f"作品 #{i.id}"
            result_items.append(item_dict)

        return {
            "total": total,
            "items": result_items,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load generation history: {str(e)}")


@router.post("/history/favorites/{generation_id}", response_model=dict)
async def add_favorite(
    generation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    gen = db.query(MusicGeneration).filter(MusicGeneration.id == generation_id, MusicGeneration.user_id == current_user.id).first()
    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")
        
    fav = db.query(UserFavorite).filter(UserFavorite.user_id == current_user.id, UserFavorite.generation_id == generation_id).first()
    if fav:
        return {"code": 200, "message": "Already favorited", "is_favorited": True}
        
    new_fav = UserFavorite(user_id=current_user.id, generation_id=generation_id)
    db.add(new_fav)
    db.commit()
    return {"code": 200, "message": "Favorited successfully", "is_favorited": True}


@router.delete("/history/favorites/{generation_id}", response_model=dict)
async def remove_favorite(
    generation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fav = db.query(UserFavorite).filter(UserFavorite.user_id == current_user.id, UserFavorite.generation_id == generation_id).first()
    if not fav:
        return {"code": 200, "message": "Not favorited", "is_favorited": False}
        
    db.delete(fav)
    db.commit()
    return {"code": 200, "message": "Unfavorited successfully", "is_favorited": False}


@router.get("/history/analyses", response_model=dict)
async def list_analysis_history(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skip, limit = _parse_pagination(skip, limit)
    try:
        q = db.query(EmotionAnalysis).filter(EmotionAnalysis.user_id == current_user.id)
        total = q.count()
        items = (
            q.order_by(EmotionAnalysis.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        ids = [int(i.id) for i in items]
        meta_map = {}
        if ids:
            metas = (
                db.query(EmotionAnalysisMeta)
                .filter(EmotionAnalysisMeta.user_id == int(current_user.id))
                .filter(EmotionAnalysisMeta.analysis_id.in_(ids))
                .all()
            )
            meta_map = {int(m.analysis_id): m for m in metas}
        return {
            "total": total,
            "items": [
                {
                    "id": int(i.id),
                    "generation_id": int(i.generation_id) if i.generation_id is not None else None,
                    "audio_source_url": i.audio_source_url,
                    "emotion_label": i.emotion_label,
                    "mood_tags": (meta_map.get(int(i.id)).mood_tags if meta_map.get(int(i.id)) else None),
                    "descriptions": (meta_map.get(int(i.id)).descriptions if meta_map.get(int(i.id)) else None),
                    "user_summary": (meta_map.get(int(i.id)).user_summary if meta_map.get(int(i.id)) else None),
                    "rationale": (meta_map.get(int(i.id)).rationale if meta_map.get(int(i.id)) else None),
                    "dynamic_keywords": (meta_map.get(int(i.id)).dynamic_keywords if meta_map.get(int(i.id)) else None),
                    "created_at": i.created_at.isoformat() if i.created_at else None,
                }
                for i in items
            ],
        }
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to load analysis history")


@router.patch("/history/generations/{generation_id}/title", response_model=dict)
async def rename_generation(
    generation_id: int,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = str(payload.get("title") or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="title is required")
    if len(title) > 120:
        raise HTTPException(status_code=400, detail="title too long")

    gen = db.query(MusicGeneration).filter(MusicGeneration.id == generation_id, MusicGeneration.user_id == current_user.id).first()
    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")

    asset = (
        db.query(MediaAsset)
        .filter(MediaAsset.user_id == current_user.id)
        .filter(MediaAsset.generation_id == generation_id)
        .filter(MediaAsset.source_type == "generation")
        .first()
    )
    if asset:
        asset.title = title
        asset.updated_at = datetime.utcnow()
        db.add(asset)
        db.commit()
        return {"code": 200, "message": "updated", "title": title}

    if not gen.audio_url:
        raise HTTPException(status_code=400, detail="Generation has no audio to bind title")

    new_asset = MediaAsset(
        user_id=current_user.id,
        source_type="generation",
        generation_id=generation_id,
        analysis_id=None,
        file_url=gen.audio_url,
        original_filename=None,
        title=title,
        category=None,
        tags=None,
    )
    db.add(new_asset)
    db.commit()
    return {"code": 200, "message": "updated", "title": title}


@router.delete("/history/generations/{generation_id}", response_model=dict)
async def delete_generation(
    generation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _delete_generation_by_id(db=db, user_id=int(current_user.id), generation_id=int(generation_id))
    return {"code": 200, "message": "deleted"}


@router.delete("/history/analyses/{analysis_id}", response_model=dict)
async def delete_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _delete_analysis_by_id(db=db, user_id=int(current_user.id), analysis_id=int(analysis_id))
    return {"code": 200, "message": "deleted"}


@router.post("/history/generations/batch-delete", response_model=dict)
async def batch_delete_generations(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ids = payload.get("ids") or []
    if not isinstance(ids, list) or len(ids) == 0:
        raise HTTPException(status_code=400, detail="ids is required")
    user_id = int(current_user.id)
    deleted = 0
    for raw in ids:
        try:
            gid = int(raw)
        except Exception:
            continue
        _delete_generation_by_id(db=db, user_id=user_id, generation_id=gid)
        deleted += 1
    return {"code": 200, "data": {"deleted": deleted}}


@router.post("/history/analyses/batch-delete", response_model=dict)
async def batch_delete_analyses(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ids = payload.get("ids") or []
    if not isinstance(ids, list) or len(ids) == 0:
        raise HTTPException(status_code=400, detail="ids is required")
    user_id = int(current_user.id)
    deleted = 0
    for raw in ids:
        try:
            aid = int(raw)
        except Exception:
            continue
        _delete_analysis_by_id(db=db, user_id=user_id, analysis_id=aid)
        deleted += 1
    return {"code": 200, "data": {"deleted": deleted}}


@router.post("/history/generations/zip")
async def zip_generations(
    background_tasks: BackgroundTasks,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ids = payload.get("ids") or []
    if not isinstance(ids, list) or len(ids) == 0:
        raise HTTPException(status_code=400, detail="ids is required")
    user_id = int(current_user.id)
    gen_ids = []
    for raw in ids:
        try:
            gen_ids.append(int(raw))
        except Exception:
            continue
    if not gen_ids:
        raise HTTPException(status_code=400, detail="ids is invalid")

    gens = (
        db.query(MusicGeneration.id, MusicGeneration.audio_url)
        .filter(MusicGeneration.user_id == user_id)
        .filter(MusicGeneration.id.in_(gen_ids))
        .all()
    )
    titles = (
        db.query(MediaAsset.generation_id, MediaAsset.title)
        .filter(MediaAsset.user_id == user_id)
        .filter(MediaAsset.source_type == "generation")
        .filter(MediaAsset.generation_id.in_(gen_ids))
        .all()
    )
    title_map = {int(r[0]): (r[1] or "") for r in titles if r[0] is not None}

    zip_items: list[tuple[str, str]] = []
    for gid, url in gens:
        p = _static_path_from_url(url or "")
        if not p:
            continue
        ext = os.path.splitext(p)[1] or ".wav"
        base = _safe_zip_name(title_map.get(int(gid)) or f"generation_{gid}")
        arc = f"{base}_{gid}{ext}"
        zip_items.append((p, arc))

    if not zip_items:
        raise HTTPException(status_code=404, detail="No files to zip")

    zip_path = _build_zip_file(zip_items)
    background_tasks.add_task(os.remove, zip_path)
    return FileResponse(zip_path, filename=f"generations_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.zip", media_type="application/zip")


@router.post("/history/analyses/zip")
async def zip_analyses(
    background_tasks: BackgroundTasks,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ids = payload.get("ids") or []
    if not isinstance(ids, list) or len(ids) == 0:
        raise HTTPException(status_code=400, detail="ids is required")
    user_id = int(current_user.id)
    ana_ids = []
    for raw in ids:
        try:
            ana_ids.append(int(raw))
        except Exception:
            continue
    if not ana_ids:
        raise HTTPException(status_code=400, detail="ids is invalid")

    rows = (
        db.query(EmotionAnalysis.id, EmotionAnalysis.audio_source_url)
        .filter(EmotionAnalysis.user_id == user_id)
        .filter(EmotionAnalysis.id.in_(ana_ids))
        .all()
    )
    zip_items: list[tuple[str, str]] = []
    for aid, url in rows:
        p = _static_path_from_url(url or "")
        if not p:
            continue
        ext = os.path.splitext(p)[1] or ".wav"
        arc = f"analysis_{aid}{ext}"
        zip_items.append((p, arc))

    if not zip_items:
        raise HTTPException(status_code=404, detail="No files to zip")

    zip_path = _build_zip_file(zip_items)
    background_tasks.add_task(os.remove, zip_path)
    return FileResponse(zip_path, filename=f"analyses_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.zip", media_type="application/zip")


@router.get("/history/generations/{generation_id}/package")
async def download_generation_package(
    generation_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    gen = (
        db.query(MusicGeneration)
        .filter(MusicGeneration.id == int(generation_id))
        .filter(MusicGeneration.user_id == int(current_user.id))
        .first()
    )
    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")
    if not gen.audio_url:
        raise HTTPException(status_code=400, detail="Audio not ready")

    p = _static_path_from_url(gen.audio_url)
    if not p or not os.path.isfile(p):
        raise HTTPException(status_code=404, detail="Audio file not found")

    asset = (
        db.query(MediaAsset)
        .filter(MediaAsset.user_id == int(current_user.id))
        .filter(MediaAsset.source_type == "generation")
        .filter(MediaAsset.generation_id == int(generation_id))
        .first()
    )
    title = (asset.title if asset else "") or f"generation_{generation_id}"
    safe_title = _safe_zip_name(title)
    style = asset.category if asset else None
    tags = asset.tags if asset and isinstance(asset.tags, dict) else {}

    analyses = (
        db.query(EmotionAnalysis)
        .filter(EmotionAnalysis.user_id == int(current_user.id))
        .filter(EmotionAnalysis.generation_id == int(generation_id))
        .order_by(EmotionAnalysis.created_at.desc())
        .all()
    )
    analysis_ids = [int(a.id) for a in analyses]
    meta_map = {}
    if analysis_ids:
        metas = (
            db.query(EmotionAnalysisMeta)
            .filter(EmotionAnalysisMeta.user_id == int(current_user.id))
            .filter(EmotionAnalysisMeta.analysis_id.in_(analysis_ids))
            .all()
        )
        meta_map = {int(m.analysis_id): m for m in metas}
    analyses_data = []
    for a in analyses:
        m = meta_map.get(int(a.id))
        analyses_data.append(
            {
                "id": int(a.id),
                "generation_id": int(a.generation_id) if a.generation_id is not None else None,
                "audio_source_url": a.audio_source_url,
                "emotion_label": a.emotion_label,
                "mood_tags": (m.mood_tags if m else None),
                "descriptions": (m.descriptions if m else None),
                "user_summary": (m.user_summary if m else None),
                "rationale": (m.rationale if m else None),
                "dynamic_keywords": (m.dynamic_keywords if m else None),
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
        )

    meta = {
        "generation": {
            "id": int(gen.id),
            "task_id": gen.task_id,
            "task_status": gen.task_status,
            "prompt_text": gen.prompt_text,
            "audio_url": gen.audio_url,
            "title": title,
            "style": style,
            "created_at": gen.created_at.isoformat() if gen.created_at else None,
            "completed_at": gen.completed_at.isoformat() if gen.completed_at else None,
            "model_id": tags.get("model_id"),
            "model_name": tags.get("model_name"),
            "generate_url": tags.get("generate_url"),
        }
    }

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    zip_path = tmp.name
    tmp.close()
    ext = os.path.splitext(p)[1] or ".wav"
    arc_audio = f"{safe_title}_{generation_id}{ext}"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(p, arcname=arc_audio)
        zf.writestr("generation.json", json.dumps(meta, ensure_ascii=False, indent=2))
        zf.writestr("analyses.json", json.dumps({"items": analyses_data}, ensure_ascii=False, indent=2))

    background_tasks.add_task(os.remove, zip_path)
    filename = f"{safe_title}_{generation_id}_package.zip"
    return FileResponse(zip_path, filename=filename, media_type="application/zip")
