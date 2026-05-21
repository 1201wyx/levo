from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
import os
import uuid

from app.api.v1.endpoints import get_current_user
from app.db.database import get_db
from app.models.models import User
from app.schemas.schemas_auth import PasswordChange, UserOut, UserUpdate
from app.core.security import get_password_hash, verify_password
from app.core.config import settings

router = APIRouter()


def _require_admin(current_user: User) -> None:
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin privileges required")


@router.get("/users/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.put("/users/me", response_model=UserOut)
async def update_me(
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    try:
        if payload.bio is not None:
            current_user.bio = payload.bio
        if payload.avatar_url is not None:
            current_user.avatar_url = payload.avatar_url
        if payload.age is not None:
            current_user.age = payload.age
        if payload.birthday is not None:
            current_user.birthday = payload.birthday
        if payload.zodiac is not None:
            current_user.zodiac = payload.zodiac
        if payload.phone is not None:
            current_user.phone = payload.phone
        db.add(current_user)
        db.commit()
        db.refresh(current_user)
        return current_user
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to update profile")


def _resolve_image_ext(filename: str, content_type: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in {".jpg", ".jpeg", ".png", ".webp"}:
        return ".jpg" if ext == ".jpeg" else ext
    ct = (content_type or "").lower()
    if "png" in ct:
        return ".png"
    if "webp" in ct:
        return ".webp"
    if "jpeg" in ct or "jpg" in ct:
        return ".jpg"
    return ""


@router.post("/users/me/avatar", response_model=UserOut)
async def upload_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    content_type = (file.content_type or "").lower()
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are allowed")
    ext = _resolve_image_ext(file.filename or "", content_type)
    if not ext:
        raise HTTPException(status_code=400, detail="Unsupported image type")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 5MB)")

    avatars_dir = os.path.join(settings.STATIC_DIR, "avatars")
    os.makedirs(avatars_dir, exist_ok=True)
    filename = f"avatar_u{current_user.id}_{uuid.uuid4().hex[:10]}{ext}"
    saved_path = os.path.join(avatars_dir, filename)
    with open(saved_path, "wb") as f:
        f.write(data)

    old_url = (current_user.avatar_url or "").strip()
    current_user.avatar_url = f"/static/avatars/{filename}"

    try:
        db.add(current_user)
        db.commit()
        db.refresh(current_user)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to update avatar")

    try:
        if old_url.startswith("/static/avatars/"):
            old_name = old_url.split("/static/avatars/", 1)[1]
            old_path = os.path.join(avatars_dir, old_name)
            if os.path.isfile(old_path):
                os.remove(old_path)
    except Exception:
        pass

    return current_user


@router.put("/users/me/password", response_model=dict)
async def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not verify_password(payload.old_password, current_user.password_hash):
            raise HTTPException(status_code=400, detail="Old password is incorrect")
        current_user.password_hash = get_password_hash(payload.new_password)
        db.add(current_user)
        db.commit()
        return {"status": "success", "message": "密码修改成功"}
    except HTTPException:
        raise
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to change password")


@router.delete("/users/me", response_model=dict)
async def deactivate_me(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        current_user.is_active = False
        db.add(current_user)
        db.commit()
        return {"status": "success", "message": "账号已注销"}
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to deactivate account")


@router.get("/admin/users", response_model=dict)
async def admin_list_users(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skip = max(0, int(skip))
    limit = max(1, min(200, int(limit)))

    try:
        q = db.query(User)
        total = q.count()
        items = q.order_by(User.id.asc()).offset(skip).limit(limit).all()
        return {"total": total, "items": [UserOut.model_validate(u).model_dump() for u in items]}
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to list users")


@router.delete("/admin/users/{user_id}", response_model=dict)
async def admin_deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        user.is_active = False
        db.add(user)
        db.commit()
        return {"status": "success", "message": "用户已封禁/注销", "user_id": user.id}
    except HTTPException:
        raise
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to deactivate user")


@router.put("/admin/users/{user_id}/activate", response_model=dict)
async def admin_activate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        user.is_active = True
        db.add(user)
        db.commit()
        return {"status": "success", "message": "用户已恢复", "user_id": user.id}
    except HTTPException:
        raise
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail="Failed to activate user")
