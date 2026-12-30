import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import error_responses
from app.core.rate_limit import upload_limit
from app.core.security import get_current_user, require_active
from app.db.session import get_db
from app.models.entities import Report, ReportImage, ReportStatus, User, UserRole
from app.modules.images.schemas import ImageUploadResponse
from app.modules.images.service import save_uploaded_image, stored_file

router = APIRouter(responses=error_responses(400, 401, 403, 404, 413, 429, 503))


def find_image(db, image_id, lock=True):
    if not re.fullmatch(r"[a-f0-9]{32}", image_id):
        raise HTTPException(400, "Invalid image ID")
    keys = [image_id + ext for ext in (".jpg", ".png", ".webp", ".jpeg")] + [image_id]
    query = db.query(ReportImage).filter(ReportImage.object_key.in_(keys))
    row = (query.with_for_update() if lock else query).first()
    if row is None:
        raise HTTPException(404, "Image not found")
    return row


@router.post("", response_model=ImageUploadResponse)
def upload_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(upload_limit),
):
    metadata = save_uploaded_image(file)
    row = ReportImage(
        owner_id=current_user.id,
        object_key=metadata["filename"],
        mime=metadata["mime"],
        width=metadata["width"],
        height=metadata["height"],
    )
    try:
        require_active(db, current_user.id)
        db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        (Path(settings.UPLOAD_DIR) / metadata["filename"]).unlink(missing_ok=True)
        raise
    return ImageUploadResponse(**metadata)


@router.get("/{image_id}")
def get_image(image_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Signed-in users see the photo of any report they can open, so that they vote on evidence.
    Photos of rejected reports, and photos not attached to a report, stay with sender and reviewers."""
    row = find_image(db, image_id, lock=False)
    report = db.get(Report, row.report_id) if row.report_id is not None else None
    shared = report is not None and report.status != ReportStatus.REJECTED
    if not shared and row.owner_id != current_user.id and current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(403, "Private image access denied")
    path = stored_file(row.object_key)
    if path is None:
        raise HTTPException(404, "Image object missing")
    return FileResponse(
        path,
        media_type=row.mime,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )
