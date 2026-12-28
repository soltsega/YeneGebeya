"""Shared media storage helper (local cache + PostgreSQL stored_media fallback)."""

from __future__ import annotations

import mimetypes
import os
import secrets
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal
from app.core.security import auth_settings


def _storage_root() -> Path:
    configured = Path(
        os.environ.get("LOCAL_STORAGE_DIR", auth_settings.local_storage_dir)
    )
    try:
        configured.mkdir(parents=True, exist_ok=True)
        return configured
    except OSError:
        fallback = Path("./uploads")
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _content_type(path: str) -> str:
    guessed, _ = mimetypes.guess_type(path)
    return guessed or "application/octet-stream"


def _db_put(rel_path: str, data: bytes) -> None:
    try:
        with SessionLocal() as db:
            db.execute(
                text(
                    """
                    INSERT INTO stored_media (path, content_type, data)
                    VALUES (:path, :ctype, :data)
                    ON CONFLICT (path) DO UPDATE
                    SET content_type = EXCLUDED.content_type, data = EXCLUDED.data
                    """
                ),
                {"path": rel_path, "ctype": _content_type(rel_path), "data": data},
            )
            db.commit()
    except SQLAlchemyError:
        # Unit-test databases using schema.sql only do not have stored_media.
        pass


def _db_get(rel_path: str) -> tuple[bytes, str] | None:
    try:
        with SessionLocal() as db:
            row = db.execute(
                text("SELECT data, content_type FROM stored_media WHERE path = :path"),
                {"path": rel_path},
            ).one_or_none()
            if row is None:
                return None
            return bytes(row.data), str(row.content_type)
    except SQLAlchemyError:
        return None


def _db_delete(rel_path: str) -> None:
    try:
        with SessionLocal() as db:
            db.execute(
                text("DELETE FROM stored_media WHERE path = :path"),
                {"path": rel_path},
            )
            db.commit()
    except SQLAlchemyError:
        pass


def save_bytes(data: bytes, subdir: str, ext: str) -> str:
    """Persist ``data`` under a random filename and return its relative path."""
    root = _storage_root() / subdir
    root.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(16)}{ext}"
    (root / name).write_bytes(data)
    rel_path = f"{subdir.strip('/')}/{name}"
    _db_put(rel_path, data)
    return rel_path


def read_bytes(rel_path: str) -> tuple[bytes, str] | None:
    """Read media bytes from local cache or PostgreSQL ``stored_media``."""
    clean = rel_path.lstrip("/")
    if ".." in Path(clean).parts:
        return None
    local_file = _storage_root() / clean
    if local_file.is_file():
        return local_file.read_bytes(), _content_type(clean)

    from_db = _db_get(clean)
    if from_db is None:
        return None
    data, ctype = from_db
    try:
        local_file.parent.mkdir(parents=True, exist_ok=True)
        local_file.write_bytes(data)
    except OSError:
        pass
    return data, ctype


def delete_path(rel_path: str | None) -> None:
    if not rel_path:
        return
    clean = rel_path.lstrip("/")
    try:
        target = _storage_root() / clean
        if target.is_file():
            target.unlink()
    except OSError:
        pass
    _db_delete(clean)


def url(path: str | None) -> str | None:
    if not path:
        return None
    base = os.environ.get("PUBLIC_STORAGE_BASE_URL", "/media").rstrip("/")
    return f"{base}/{path.lstrip('/')}"
