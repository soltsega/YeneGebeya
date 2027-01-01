"""Shared JWT authentication, password hashing, and user dependencies (S2/N2 seam)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db

DbDep = Annotated[Session, Depends(get_db)]


class AuthSettings(BaseSettings):
    jwt_secret_key: str = "dev-local-secret-change-me"
    jwt_expire_hours: int = 24
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    local_storage_dir: str = "./uploads"

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


auth_settings = AuthSettings()


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    role: str
    status: str


_argon2 = PasswordHasher()


def hash_password(password: str) -> str:
    return _argon2.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    if password_hash.startswith("$argon2"):
        try:
            return _argon2.verify(password_hash, password)
        except (InvalidHashError, VerificationError):
            return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_access_token(user_id: int) -> tuple[str, int]:
    expires_in = max(60, min(86400, auth_settings.jwt_expire_hours * 3600))
    now = int(time.time())
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url_encode(
        json.dumps({"sub": str(user_id), "iat": now, "exp": now + expires_in}).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(
        auth_settings.jwt_secret_key.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}", expires_in


def decode_access_token(token: str) -> int | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        auth_settings.jwt_secret_key.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(actual_sig, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return int(payload["sub"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None


def _extract_bearer(request: Request) -> str | None:
    auth = request.headers.get("Authorization")
    if not auth:
        return None
    scheme, _, token = auth.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _load_user(db: Session, user_id: int) -> AuthenticatedUser | None:
    row = db.execute(
        text("SELECT id, role, status FROM users WHERE id = :uid"),
        {"uid": user_id},
    ).one_or_none()
    if row is None:
        return None
    return AuthenticatedUser(id=int(row.id), role=row.role, status=row.status)


def optional_user(
    request: Request,
    db: DbDep,
) -> AuthenticatedUser | None:
    token = _extract_bearer(request)
    if not token:
        return None
    uid = decode_access_token(token)
    if uid is None:
        return None
    user = _load_user(db, uid)
    if user is None or user.status != "active":
        return None
    return user


def require_user(
    request: Request,
    db: DbDep,
) -> AuthenticatedUser:
    token = _extract_bearer(request)
    if not token:
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "Please sign in to continue."},
        )
    uid = decode_access_token(token)
    if uid is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "Invalid or expired session."},
        )
    user = _load_user(db, uid)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "Please sign in to continue."},
        )
    if user.status == "suspended":
        raise HTTPException(
            status_code=403,
            detail={"code": "USER_SUSPENDED", "message": "This account is suspended."},
        )
    return user


def require_admin(
    user: Annotated[AuthenticatedUser, Depends(require_user)],
) -> AuthenticatedUser:
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail={"code": "FORBIDDEN", "message": "Administrator access required."},
        )
    return user
