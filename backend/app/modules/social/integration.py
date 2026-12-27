"""Stand-ins for shared services that are not merged yet.

Replace with ``require_user`` (N2) and the shared transaction, media URL and
error handlers (S2) when they land.
"""

import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Protocol

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from .errors import NotAuthenticated, SocialError


class CurrentUser(Protocol):
    id: int


def current_user() -> CurrentUser:
    """Answers 401 until N2 is merged. Tests override this dependency."""
    raise NotAuthenticated()


@contextmanager
def transaction(db: Session) -> Iterator[Session]:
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


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


class EnvelopeRoute(APIRoute):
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
