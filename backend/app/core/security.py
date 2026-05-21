from datetime import datetime, timedelta
from typing import Any, Union
from jose import jwt
from app.core.config import settings

import bcrypt
import hashlib

def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    if isinstance(hashed_password, str) and hashed_password.startswith("$2"):
        prehashed = hashlib.sha256(plain_password.encode("utf-8")).digest()
        try:
            return bcrypt.checkpw(prehashed, hashed_password.encode("utf-8"))
        except Exception:
            return False
    return plain_password == hashed_password

def get_password_hash(password: str) -> str:
    prehashed = hashlib.sha256(password.encode("utf-8")).digest()
    hashed = bcrypt.hashpw(prehashed, bcrypt.gensalt())
    return hashed.decode("utf-8")

def create_access_token(
    subject: Union[str, Any], expires_delta: timedelta = None
) -> str:
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode = {"exp": expire, "sub": str(subject)}
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt
