from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app.db.database import get_db
from app.models.models import User
from app.schemas.schemas_auth import UserCreate, UserLogin, Token, EmailSchema
from app.core.security import verify_password, get_password_hash, create_access_token
from app.core.redis import redis_client
from redis.exceptions import RedisError
import random
import string
import smtplib
import asyncio
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import Header
from email.utils import formataddr
from app.core.config import settings
from fastapi.security import OAuth2PasswordRequestForm

router = APIRouter()

# Code Expiration (5 min)
CODE_EXPIRE_SECONDS = 300
_local_code_store = {}

def generate_verification_code(length=6):
    return ''.join(random.choices(string.digits, k=length))

async def send_email_async(email: str, code: str):
    """
    Sends the verification code via SMTP (QQ Mail).
    """
    if not settings.MAIL_PASSWORD:
        raise HTTPException(status_code=500, detail="MAIL_PASSWORD not set")

    sender_email = (settings.MAIL_USERNAME or "").strip()
    from_email = (settings.MAIL_FROM or "").strip() or sender_email
    receiver = (email or "").strip()
    if not sender_email:
        raise HTTPException(status_code=500, detail="MAIL_USERNAME not set")
    if not receiver:
        raise HTTPException(status_code=400, detail="Invalid email")
    if from_email != sender_email:
        raise HTTPException(status_code=500, detail="MAIL_FROM must match MAIL_USERNAME")

    msg = MIMEMultipart()
    msg["From"] = formataddr(("LeVo Music", sender_email))
    msg["To"] = receiver
    msg["Subject"] = Header("LeVo Music Verification Code", "utf-8")

    body_content = f"""
    <html><body><h3>Welcome!</h3><p>Your verification code is: <strong>{code}</strong></p>
    <p>This code will expire in 5 minutes.</p></body></html>
    """
    msg.attach(MIMEText(body_content, 'html', 'utf-8'))

    def _send_blocking():
        if settings.MAIL_SSL_TLS:
            server = smtplib.SMTP_SSL(settings.MAIL_SERVER, settings.MAIL_PORT, timeout=10)
        else:
            server = smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT, timeout=10)
            if settings.MAIL_STARTTLS:
                server.starttls()
        try:
            server.login(sender_email, settings.MAIL_PASSWORD)
            server.sendmail(from_email, [receiver], msg.as_string())
        finally:
            try:
                server.quit()
            except Exception:
                pass

    try:
        await asyncio.to_thread(_send_blocking)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send email: {str(e)}")

@router.post("/send-code")
async def send_code(email_data: EmailSchema):
    email = email_data.email.strip().lower()
    code = generate_verification_code()
    key = f"verify_code:{email}"
    expires_at = datetime.utcnow() + timedelta(seconds=CODE_EXPIRE_SECONDS)
    _local_code_store[email] = (code, expires_at)
    try:
        redis_client.set(key, code, ex=CODE_EXPIRE_SECONDS)
    except RedisError:
        pass
    if settings.MAIL_PASSWORD and settings.MAIL_USERNAME:
        await send_email_async(email, code)
        return {"message": "Verification code sent"}
    return {"message": "Verification code generated (debug)", "debug_code": code}

@router.post("/register")
async def register(user: UserCreate, verification_code: str, db: Session = Depends(get_db)):
    email = user.email.strip().lower()
    input_code = (verification_code or "").strip()
    print(f"[REGISTER] Start for email: {email}")
    # Verify code
    key = f"verify_code:{email}"
    stored_code = None
    try:
        stored_code = redis_client.get(key)
    except RedisError:
        stored_code = None
    if not stored_code:
        local_entry = _local_code_store.get(email)
        if local_entry:
            local_code, local_expires_at = local_entry
            if datetime.utcnow() <= local_expires_at:
                stored_code = local_code
    print(f"[REGISTER] Stored code: {stored_code}, Input code: {input_code}")

    if not stored_code or str(stored_code).strip() != input_code:
        print("[REGISTER] Code verification failed")
        raise HTTPException(status_code=400, detail="Invalid or expired verification code")
    
    # Check existing
    print("[REGISTER] Checking existing user...")
    if db.query(User).filter(User.email == email).first():
        print("[REGISTER] Email exists")
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == user.username).first():
        print("[REGISTER] Username exists")
        raise HTTPException(status_code=400, detail="Username already registered")
    
    # Create user
    try:
        print("[REGISTER] Creating user object...")
        new_user = User(
            username=user.username,
            email=email,
            password_hash=get_password_hash(user.password),
            mbti_type="未知"
        )
        print("[REGISTER] Adding to DB...")
        db.add(new_user)
        print("[REGISTER] Committing...")
        db.commit()
        print("[REGISTER] Refreshing...")
        db.refresh(new_user)
        print(f"[REGISTER] Success! User ID: {new_user.id}")
        try:
            redis_client.delete(key)
        except RedisError:
            pass
        _local_code_store.pop(email, None)
        return {"status": "success", "message": "注册成功", "user_id": new_user.id}
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        print(f"[REGISTER] DATABASE ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/login", response_model=Token)
async def login(user_credentials: UserLogin, db: Session = Depends(get_db)):
    identifier = user_credentials.identifier.strip()
    if "@" in identifier:
        email = identifier.lower()
        user = db.query(User).filter(User.email == email).first()
    else:
        user = db.query(User).filter(User.username == identifier).first()
    if not user or not verify_password(user_credentials.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if hasattr(user, "is_active") and not user.is_active:
        raise HTTPException(status_code=403, detail="Inactive account")
    
    access_token = create_access_token(subject=user.email)
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/token", response_model=Token)
async def token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    identifier = (form_data.username or "").strip()
    password = form_data.password or ""
    if "@" in identifier:
        email = identifier.lower()
        user = db.query(User).filter(User.email == email).first()
    else:
        user = db.query(User).filter(User.username == identifier).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if hasattr(user, "is_active") and not user.is_active:
        raise HTTPException(status_code=403, detail="Inactive account")

    access_token = create_access_token(subject=user.email)
    return {"access_token": access_token, "token_type": "bearer"}
