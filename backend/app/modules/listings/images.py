"""Image validation, resizing, and thumbnail generation (L2, NFR-PE-03, NFR-SE-05)."""

from __future__ import annotations

from io import BytesIO

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core import storage

from .errors import InvalidInput

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_LONG_SIDE = 1280
MAX_THUMB_BYTES = 100 * 1024
_FORMAT_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def process_upload(upload: UploadFile) -> tuple[str, str]:
    """Validate, resize, thumbnail, and store a listing image.

    Returns ``(file_path, thumb_path)``.
    """
    data = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise InvalidInput("Uploaded image is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise InvalidInput("Image must be 5 MB or smaller.")

    try:
        with Image.open(BytesIO(data)) as probe:
            fmt = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, OSError, ValueError):
        raise InvalidInput("Unsupported or corrupted image file.") from None

    ext = _FORMAT_EXT.get(fmt)
    if ext is None:
        raise InvalidInput("Image must be JPEG, PNG, or WebP.")

    with Image.open(BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")

        full = img.copy()
        if max(full.size) > MAX_LONG_SIDE:
            full.thumbnail((MAX_LONG_SIDE, MAX_LONG_SIDE), Image.Resampling.LANCZOS)

        full_buf = BytesIO()
        save_img = full.convert("RGB") if fmt == "JPEG" else full
        save_img.save(full_buf, format=fmt, quality=85, optimize=True)
        file_path = storage.save_bytes(full_buf.getvalue(), "listings", ext)

        thumb_base = img.convert("RGB")
        thumb_base.thumbnail((480, 480), Image.Resampling.LANCZOS)
        thumb_bytes = b""
        for quality in (80, 65, 50, 35):
            buf = BytesIO()
            thumb_base.save(buf, format="JPEG", quality=quality, optimize=True)
            thumb_bytes = buf.getvalue()
            if len(thumb_bytes) <= MAX_THUMB_BYTES:
                break
        if len(thumb_bytes) > MAX_THUMB_BYTES:
            thumb_base.thumbnail((240, 240), Image.Resampling.LANCZOS)
            buf = BytesIO()
            thumb_base.save(buf, format="JPEG", quality=45, optimize=True)
            thumb_bytes = buf.getvalue()

        thumb_path = storage.save_bytes(thumb_bytes, "listings/thumbs", ".jpg")
        return file_path, thumb_path
