"""Schemas for auth and users endpoints (mirrors docs/openapi.json)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.messaging.schemas import ErrorResponse

__all__ = [
    "Activity",
    "Area",
    "AuthResponse",
    "Category",
    "ErrorResponse",
    "LoginIn",
    "MeUser",
    "PasswordChange",
    "ProfileUpdate",
    "PublicUser",
    "RegisterIn",
]


class Area(BaseModel):
    id: int
    name: str


class Category(BaseModel):
    id: int
    name: str


class Activity(BaseModel):
    sold: int
    given_away: int
    exchanged: int


class PublicUser(BaseModel):
    """Shown to everyone. Never contains email."""

    id: int
    display_name: str
    photo_url: str | None
    bio: str | None
    area: str | None
    joined_at: datetime
    activity: Activity


class MeUser(PublicUser):
    """Only returned to the account owner."""

    full_name: str
    email: str
    role: str
    area_id: int | None


class AuthResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="seconds; at most 86400")
    user: MeUser


class RegisterIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str = Field(min_length=8, max_length=64)


class LoginIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    display_name: str | None = Field(default=None, min_length=2, max_length=50)
    bio: str | None = Field(default=None, max_length=300)
    area_id: int | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=64)
