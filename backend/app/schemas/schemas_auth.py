from pydantic import BaseModel, EmailStr, Field, ConfigDict, validator, root_validator
from typing import Optional
from datetime import date, datetime
import re

class UserBase(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    email: EmailStr

class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=15)

    @validator('password')
    def password_complexity(cls, v):
        if not re.match(r'^[A-Za-z0-9]+$', v):
            raise ValueError('Password must contain only letters and numbers')
        return v

class UserLogin(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=100)
    password: str

    @root_validator(pre=True)
    def _coerce_identifier(cls, values):
        if isinstance(values, dict) and "identifier" not in values:
            if "email" in values:
                values["identifier"] = values["email"]
            elif "username" in values:
                values["identifier"] = values["username"]
        return values

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenPayload(BaseModel):
    sub: Optional[str] = None

class UserOut(UserBase):
    id: int
    is_admin: bool = False
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    age: Optional[int] = None
    birthday: Optional[date] = None
    zodiac: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    bio: Optional[str] = Field(None, max_length=255)
    avatar_url: Optional[str] = Field(None, max_length=512)
    age: Optional[int] = Field(None, ge=0, le=150)
    birthday: Optional[date] = None
    zodiac: Optional[str] = Field(None, max_length=16)
    phone: Optional[str] = Field(None, max_length=32)
    model_config = ConfigDict(extra="forbid")

class PasswordChange(BaseModel):
    old_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=15)

    @validator('new_password')
    def new_password_complexity(cls, v):
        if not re.match(r'^[A-Za-z0-9]+$', v):
            raise ValueError('Password must contain only letters and numbers')
        return v

class EmailSchema(BaseModel):
    email: EmailStr
