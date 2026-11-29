"""Bounded image validation and private local-volume storage."""

import io
import uuid
import warnings
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps

from app.core.config import settings

FORMATS = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}


def validate_image(file: UploadFile):
    limit = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    try:
        contents = file.file.read(limit + 1)
    except OSError:
        raise HTTPException(400, "Cannot read image upload") from None
    if len(contents) > limit:
        raise HTTPException(413, "Image exceeds byte limit")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(contents)) as img:
                fmt, width, height = img.format, img.width, img.height
                if width * height > 25_000_000:
                    raise HTTPException(413, "Image exceeds pixel limit")
                if fmt not in FORMATS or FORMATS[fmt][0] != file.content_type:
                    raise HTTPException(400, "Image content and MIME do not match")
                img.verify()
            with Image.open(io.BytesIO(contents)) as img:
                img.load()
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(413, "Image exceeds pixel limit") from None
    except Exception:
        raise HTTPException(400, "Invalid or truncated image") from None
    return contents, fmt, width, height


def image_url(object_key: str) -> str:
    return f"/api/v1/images/{Path(object_key).stem}"


def strip_metadata(contents: bytes, fmt: str) -> tuple[bytes, int, int]:
    """Re-encode pixels only. EXIF (GPS, device, time), XMP and PNG text chunks are
    dropped; EXIF orientation is applied first so the stored photo stays upright."""
    with Image.open(io.BytesIO(contents)) as source:
        img = ImageOps.exif_transpose(source)
        out = io.BytesIO()
        if fmt == "JPEG":
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            img.save(out, "JPEG", quality=90, optimize=True)
        elif fmt == "PNG":
            img.save(out, "PNG", optimize=True)
        else:
            img.save(out, "WEBP", quality=90)
        return out.getvalue(), img.width, img.height


def save_uploaded_image(file: UploadFile) -> dict:
    contents, fmt, _, _ = validate_image(file)
    try:
        contents, width, height = strip_metadata(contents, fmt)
    except Exception:
        raise HTTPException(400, "Invalid or truncated image") from None
    mime, ext = FORMATS[fmt]
    image_id = uuid.uuid4().hex
    filename = image_id + ext
    try:
        directory = Path(settings.UPLOAD_DIR)
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / filename).open("xb") as target:
            target.write(contents)
    except OSError:
        raise HTTPException(503, "Image storage unavailable") from None
    return dict(
        image_id=image_id,
        filename=filename,
        mime=mime,
        width=width,
        height=height,
        size_bytes=len(contents),
        url=image_url(filename),
    )
