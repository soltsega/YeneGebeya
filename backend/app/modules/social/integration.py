"""Temporary seams for shared services not merged yet (S2, N2)."""

import os
import secrets
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Protocol

from fastapi import Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app.core.security import auth_settings, require_user

from .errors import InvalidInput, SocialError

ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


class CurrentUser(Protocol):
    id: int


current_user = require_user


@contextmanager
def transaction(db: Session) -> Iterator[Session]:
    """Commit once at the end, roll back on any error (NFR-RE-03)."""
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def media_url(path: str | None) -> str | None:
    if not path:
        return None
    base = os.environ.get("PUBLIC_STORAGE_BASE_URL", "/media").rstrip("/")
    return f"{base}/{path.lstrip('/')}"


def save_post_image(upload: UploadFile) -> str:
    """Validate and save an optional post image to local dev storage (S2 seam)."""
    content_type = (upload.content_type or "").lower()
    ext = ALLOWED_IMAGE_TYPES.get(content_type)
    if ext is None:
        raise InvalidInput("Image must be JPEG, PNG, or WebP.")
    data = upload.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise InvalidInput("Image must be 5 MB or smaller.")
    if not data:
        raise InvalidInput("Uploaded image is empty.")

    base_dir = Path(
        os.environ.get("LOCAL_STORAGE_DIR", auth_settings.local_storage_dir)
    )
    try:
        storage_dir = base_dir / "posts"
        storage_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        storage_dir = Path("./uploads/posts")
        storage_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_hex(16)}{ext}"
    (storage_dir / filename).write_bytes(data)
    return f"posts/{filename}"


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


class EnvelopeRoute(APIRoute):
    """Return social and validation errors in the shared error envelope."""

    def get_route_handler(self) -> Callable[[Request], Any]:
        handler = super().get_route_handler()

        async def envelope_handler(request: Request) -> Response:
            try:
                return await handler(request)
            except SocialError as exc:
                return _error(exc.status_code, exc.code, exc.message)
            except RequestValidationError as exc:
                first = exc.errors()[0]
                field = ".".join(str(p) for p in first["loc"][1:]) or "input"
                return _error(422, "VALIDATION_ERROR", f"{field}: {first['msg']}")

        return envelope_handler
