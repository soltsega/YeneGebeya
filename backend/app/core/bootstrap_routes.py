"""Bootstrap auth and reference endpoints matching docs/openapi.json.

Provides /areas, /categories, /auth/register, /auth/login, /auth/logout, and /me
until the full users/admin module (N1-N5) is merged.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    AuthenticatedUser,
    create_access_token,
    hash_password,
    require_user,
    verify_password,
)

router = APIRouter(tags=["auth and users"])

Db = Annotated[Session, Depends(get_db)]
User = Annotated[AuthenticatedUser, Depends(require_user)]


class AreaOut(BaseModel):
    id: int
    name: str


class CategoryOut(BaseModel):
    id: int
    name: str


class ActivityOut(BaseModel):
    sold: int
    given_away: int
    exchanged: int


class MeUserOut(BaseModel):
    id: int
    display_name: str
    photo_url: str | None
    bio: str | None
    area: str | None
    joined_at: datetime
    activity: ActivityOut
    full_name: str
    email: str
    role: str
    area_id: int | None


class AuthResponseOut(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_in: int
    user: MeUserOut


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


def _media_url(path: str | None) -> str | None:
    if not path:
        return None
    base = os.environ.get("PUBLIC_STORAGE_BASE_URL", "/media").rstrip("/")
    return f"{base}/{path.lstrip('/')}"


def _build_me(db: Session, user_id: int) -> MeUserOut:
    row = db.execute(
        text(
            """
            SELECT u.id, u.full_name, u.display_name, u.email, u.photo_path,
                   u.bio, u.area_id, u.role, u.created_at,
                   a.name AS area_name,
                   COALESCE(act.sold, 0)::int AS sold,
                   COALESCE(act.given_away, 0)::int AS given_away,
                   COALESCE(act.exchanged, 0)::int AS exchanged
            FROM users u
            LEFT JOIN areas a ON a.id = u.area_id
            LEFT JOIN user_activity act ON act.user_id = u.id
            WHERE u.id = :uid
            """
        ),
        {"uid": user_id},
    ).one()
    return MeUserOut(
        id=row.id,
        full_name=row.full_name,
        display_name=row.display_name,
        email=row.email,
        photo_url=_media_url(row.photo_path),
        bio=row.bio,
        area_id=row.area_id,
        area=row.area_name,
        role=row.role,
        joined_at=row.created_at,
        activity=ActivityOut(
            sold=row.sold,
            given_away=row.given_away,
            exchanged=row.exchanged,
        ),
    )


@router.get("/areas", operation_id="list_areas", response_model=list[AreaOut])
def list_areas(db: Db) -> list[AreaOut]:
    rows = db.execute(
        text("SELECT id, name FROM areas WHERE is_active = TRUE ORDER BY id")
    ).all()
    return [AreaOut(id=row.id, name=row.name) for row in rows]


@router.get(
    "/categories", operation_id="list_categories", response_model=list[CategoryOut]
)
def list_categories(db: Db) -> list[CategoryOut]:
    rows = db.execute(
        text("SELECT id, name FROM categories WHERE is_active = TRUE ORDER BY id")
    ).all()
    return [CategoryOut(id=row.id, name=row.name) for row in rows]


@router.post(
    "/auth/register",
    operation_id="register",
    status_code=status.HTTP_201_CREATED,
    response_model=AuthResponseOut,
)
def register(db: Db, payload: RegisterIn) -> AuthResponseOut:
    has_letter = any(ch.isalpha() for ch in payload.password)
    has_digit = any(ch.isdigit() for ch in payload.password)
    if not (has_letter and has_digit):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Password must include at least one letter and one number.",
            },
        )
    display_name = payload.full_name.strip()[:50]
    pw_hash = hash_password(payload.password)
    try:
        user_id = db.execute(
            text(
                """
                INSERT INTO users (full_name, display_name, email, password_hash)
                VALUES (:full_name, :display_name, :email, :pw_hash)
                RETURNING id
                """
            ),
            {
                "full_name": payload.full_name.strip(),
                "display_name": display_name,
                "email": payload.email.lower(),
                "pw_hash": pw_hash,
            },
        ).scalar_one()
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "EMAIL_EXISTS",
                "message": "An account with this email already exists.",
            },
        ) from None
    token, expires_in = create_access_token(int(user_id))
    return AuthResponseOut(
        token=token,
        expires_in=expires_in,
        user=_build_me(db, int(user_id)),
    )


@router.post("/auth/login", operation_id="login", response_model=AuthResponseOut)
def login(db: Db, payload: LoginIn) -> AuthResponseOut:
    row = db.execute(
        text(
            "SELECT id, password_hash, status FROM users WHERE email = :email"
        ),
        {"email": payload.email.lower()},
    ).one_or_none()
    if row is None or not verify_password(payload.password, row.password_hash):
        raise HTTPException(
            status_code=401,
            detail={
                "code": "INVALID_CREDENTIALS",
                "message": "Invalid email or password.",
            },
        )
    if row.status == "suspended":
        raise HTTPException(
            status_code=403,
            detail={
                "code": "USER_SUSPENDED",
                "message": "This account is suspended.",
            },
        )
    token, expires_in = create_access_token(int(row.id))
    return AuthResponseOut(
        token=token,
        expires_in=expires_in,
        user=_build_me(db, int(row.id)),
    )


@router.post(
    "/auth/logout",
    operation_id="logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
def logout() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", operation_id="get_me", response_model=MeUserOut)
def get_me(db: Db, user: User) -> MeUserOut:
    return _build_me(db, user.id)
