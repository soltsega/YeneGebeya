"""HTTP routes for auth, profiles, areas, and categories (N1-N4)."""

from __future__ import annotations

from io import BytesIO
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import storage
from app.core.database import get_db
from app.core.security import AuthenticatedUser, create_access_token, require_user
from app.core.tx import transaction
from app.modules.users.errors import UsersError
from app.modules.users.schemas import (
    Activity,
    Area,
    AuthResponse,
    Category,
    ErrorResponse,
    LoginIn,
    MeUser,
    PasswordChange,
    ProfileUpdate,
    PublicUser,
    RegisterIn,
)
from app.modules.users.security import hash_password, validate_password, verify_password
from app.modules.users.service import authenticate_user

ERROR_RESPONSES = {
    401: {"model": ErrorResponse, "description": "Unauthorized"},
    403: {"model": ErrorResponse, "description": "Forbidden"},
    404: {"model": ErrorResponse, "description": "Not Found"},
    409: {"model": ErrorResponse, "description": "Conflict"},
    422: {"model": ErrorResponse, "description": "Unprocessable Entity"},
}

router = APIRouter(tags=["auth and users"], responses=ERROR_RESPONSES)

Db = Annotated[Session, Depends(get_db)]
UserDep = Annotated[AuthenticatedUser, Depends(require_user)]

MAX_PHOTO_BYTES = 2 * 1024 * 1024
_FORMAT_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def _fetch_user_row(db: Session, user_id: int):
    return db.execute(
        text(
            """
            SELECT u.id, u.full_name, u.display_name, u.email, u.photo_path,
                   u.bio, u.area_id, u.role, u.status, u.created_at,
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
    ).one_or_none()


def _to_me(row) -> MeUser:
    return MeUser(
        id=row.id,
        full_name=row.full_name,
        display_name=row.display_name,
        email=row.email,
        photo_url=storage.url(row.photo_path),
        bio=row.bio,
        area_id=row.area_id,
        area=row.area_name,
        role=row.role,
        joined_at=row.created_at,
        activity=Activity(
            sold=row.sold,
            given_away=row.given_away,
            exchanged=row.exchanged,
        ),
    )


def _to_public(row) -> PublicUser:
    return PublicUser(
        id=row.id,
        display_name=row.display_name,
        photo_url=storage.url(row.photo_path),
        bio=row.bio,
        area=row.area_name,
        joined_at=row.created_at,
        activity=Activity(
            sold=row.sold,
            given_away=row.given_away,
            exchanged=row.exchanged,
        ),
    )


@router.get("/areas", operation_id="list_areas", response_model=list[Area])
def list_areas(db: Db) -> list[Area]:
    rows = db.execute(
        text("SELECT id, name FROM areas WHERE is_active = TRUE ORDER BY id")
    ).all()
    return [Area(id=r.id, name=r.name) for r in rows]


@router.get(
    "/categories", operation_id="list_categories", response_model=list[Category]
)
def list_categories(db: Db) -> list[Category]:
    rows = db.execute(
        text("SELECT id, name FROM categories WHERE is_active = TRUE ORDER BY id")
    ).all()
    return [Category(id=r.id, name=r.name) for r in rows]


@router.post(
    "/auth/register",
    operation_id="register",
    status_code=status.HTTP_201_CREATED,
    response_model=AuthResponse,
)
def register(db: Db, payload: RegisterIn) -> AuthResponse:
    try:
        validate_password(payload.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "VALIDATION_ERROR", "message": str(exc)},
        ) from exc
    pw_hash = hash_password(payload.password)
    display_name = payload.full_name.strip()[:50]
    try:
        with transaction(db):
            uid = db.execute(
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
    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "EMAIL_EXISTS",
                "message": "An account with this email already exists.",
            },
        ) from None
    token, expires_in = create_access_token(int(uid))
    row = _fetch_user_row(db, int(uid))
    return AuthResponse(token=token, expires_in=expires_in, user=_to_me(row))


@router.post("/auth/login", operation_id="login", response_model=AuthResponse)
def login(db: Db, payload: LoginIn) -> AuthResponse:
    try:
        user = authenticate_user(db, payload.email, payload.password)
        db.commit()
    except UsersError as exc:
        # Commit so failed_login_count / locked_until persists across requests.
        db.commit()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    token, expires_in = create_access_token(int(user.id))
    row = _fetch_user_row(db, int(user.id))
    return AuthResponse(token=token, expires_in=expires_in, user=_to_me(row))


@router.post(
    "/auth/logout", operation_id="logout", status_code=status.HTTP_204_NO_CONTENT
)
def logout() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", operation_id="get_me", response_model=MeUser)
def get_me(db: Db, user: UserDep) -> MeUser:
    row = _fetch_user_row(db, user.id)
    return _to_me(row)


@router.put("/me", operation_id="update_me", response_model=MeUser)
def update_me(db: Db, user: UserDep, payload: ProfileUpdate) -> MeUser:
    updates = {}
    if payload.display_name is not None:
        updates["display_name"] = payload.display_name.strip()
    if payload.bio is not None:
        updates["bio"] = payload.bio.strip() or None
    if payload.area_id is not None:
        area_exists = db.scalar(
            text("SELECT id FROM areas WHERE id = :aid AND is_active = TRUE"),
            {"aid": payload.area_id},
        )
        if area_exists is None:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid area selected.",
                },
            )
        updates["area_id"] = payload.area_id

    if updates:
        set_clause = ", ".join(f"{k} = :{k}" for k in updates)
        updates["uid"] = user.id
        with transaction(db):
            db.execute(text(f"UPDATE users SET {set_clause} WHERE id = :uid"), updates)

    return _to_me(_fetch_user_row(db, user.id))


@router.put(
    "/me/password",
    operation_id="change_password",
    status_code=status.HTTP_204_NO_CONTENT,
)
def change_password(db: Db, user: UserDep, payload: PasswordChange) -> Response:
    current_hash = db.scalar(
        text("SELECT password_hash FROM users WHERE id = :uid"),
        {"uid": user.id},
    )
    if not current_hash or not verify_password(payload.current_password, current_hash):
        raise HTTPException(
            status_code=401,
            detail={
                "code": "INVALID_CREDENTIALS",
                "message": "Current password is incorrect.",
            },
        )
    try:
        validate_password(payload.new_password)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "VALIDATION_ERROR", "message": str(exc)},
        ) from exc
    new_hash = hash_password(payload.new_password)
    with transaction(db):
        db.execute(
            text("UPDATE users SET password_hash = :pw WHERE id = :uid"),
            {"pw": new_hash, "uid": user.id},
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/photo", operation_id="upload_profile_photo", response_model=MeUser)
def upload_profile_photo(
    db: Db,
    user: UserDep,
    file: Annotated[UploadFile, File(description="JPEG, PNG or WebP, max 2 MB")],
) -> MeUser:
    data = file.file.read(MAX_PHOTO_BYTES + 1)
    if not data or len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Photo must be 2 MB or smaller.",
            },
        )
    try:
        with Image.open(BytesIO(data)) as probe:
            fmt = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Unsupported or corrupted image file.",
            },
        ) from None
    if fmt not in _FORMAT_EXT:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Photo must be JPEG, PNG, or WebP.",
            },
        )
    with Image.open(BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((512, 512), Image.Resampling.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85, optimize=True)
        new_path = storage.save_bytes(buf.getvalue(), "profiles", ".jpg")

    old_path = db.scalar(
        text("SELECT photo_path FROM users WHERE id = :uid"), {"uid": user.id}
    )
    with transaction(db):
        db.execute(
            text("UPDATE users SET photo_path = :p WHERE id = :uid"),
            {"p": new_path, "uid": user.id},
        )
    if old_path:
        storage.delete_path(old_path)
    return _to_me(_fetch_user_row(db, user.id))


@router.get("/users/{user_id}", operation_id="get_user", response_model=PublicUser)
def get_user(db: Db, user_id: int) -> PublicUser:
    row = _fetch_user_row(db, user_id)
    if row is None or row.status != "active":
        raise HTTPException(
            status_code=404,
            detail={"code": "NOT_FOUND", "message": "User not found."},
        )
    return _to_public(row)
