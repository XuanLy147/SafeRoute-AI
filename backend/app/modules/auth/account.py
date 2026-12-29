"""Password change and reset, and account deletion."""

import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.core.security import get_password_hash, verify_password
from app.models.entities import (
    CommunityVote,
    Notification,
    Report,
    ReportConditionCheck,
    ReportImage,
    ReportStatus,
    User,
    UserRole,
)
from app.modules.images.service import stored_file

logger = logging.getLogger(__name__)
RESET_CODE_MINUTES = 30
# No 0/O, 1/I/L: the code is read aloud or typed by hand. 10 characters is about 49 bits.
_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
# Serialises role changes and admin deletion so the last admin cannot disappear.
ADMIN_LOCK = "SELECT pg_advisory_xact_lock(73920261108)"


def set_password(user: User, password: str) -> None:
    """Also ends every session signed in before this moment."""
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(400, "Mật khẩu quá dài (tối đa 72 byte).")
    user.password_hash = get_password_hash(password)
    user.token_version += 1
    user.reset_code_hash = user.reset_code_expires_at = None


def _hash(code: str) -> str:
    return hashlib.sha256("".join(code.split()).replace("-", "").upper().encode()).hexdigest()


def issue_reset_code(user: User) -> tuple[str, datetime]:
    code = "".join(secrets.choice(_ALPHABET) for _ in range(10))
    user.reset_code_hash = _hash(code)
    user.reset_code_expires_at = datetime.now(UTC) + timedelta(minutes=RESET_CODE_MINUTES)
    return f"{code[:5]}-{code[5:]}", user.reset_code_expires_at


def reset_code_matches(user: User | None, code: str) -> bool:
    # Compare even without an account, so the work does not depend on whether it exists.
    stored = user.reset_code_hash if user is not None and user.reset_code_hash else "0" * 64
    same = hmac.compare_digest(stored, _hash(code))
    return bool(
        same and user is not None and user.deleted_at is None
        and user.reset_code_expires_at is not None and user.reset_code_expires_at > datetime.now(UTC)
    )


def delete_account(db: Session, user: User, password: str) -> None:
    """Remove the person, keep the public road evidence.

    Undecided reports go, with their photos. Rejected ones lose photo and description; the row
    stays because reviewers' decisions are an append-only record. Verified and resolved hazards
    stay on the map without a description. All point to an account row that identifies nobody.
    """
    db.execute(text(ADMIN_LOCK))
    # Lock order everywhere: report, then user. A reviewer deciding one of these reports holds
    # the report and then needs this user row for the notification.
    mine = select(Report).where(Report.user_id == user.id).order_by(Report.id).with_for_update()
    db.scalars(mine).all()
    db.refresh(user, with_for_update=True)
    if user.deleted_at is not None or not verify_password(password, user.password_hash):
        raise HTTPException(403, "Mật khẩu không chính xác.")
    if user.role == UserRole.ADMIN:
        others = db.scalar(
            select(func.count()).select_from(User)
            .where(User.role == UserRole.ADMIN, User.id != user.id, User.deleted_at.is_(None))
        )
        if not others:
            raise HTTPException(409, "Đây là quản trị viên cuối cùng. Hãy cấp quyền cho người khác trước.")
    photos: list[str] = []
    # Read again: nothing can be added now that the user row is locked.
    for report in db.scalars(mine.execution_options(populate_existing=True)).all():
        if report.status in (ReportStatus.PENDING_VERIFICATION, ReportStatus.REJECTED):
            photos += [i.object_key for i in report.images]
        if report.status == ReportStatus.PENDING_VERIFICATION:
            db.delete(report)
            continue
        report.description = None
        report.client_request_id = None
        if report.status == ReportStatus.REJECTED:
            for image in list(report.images):
                db.delete(image)
    db.flush()
    unattached = db.scalars(
        select(ReportImage).where(ReportImage.owner_id == user.id, ReportImage.report_id.is_(None))
    ).all()
    for image in unattached:
        photos.append(image.object_key)
        db.delete(image)
    for table in (CommunityVote, ReportConditionCheck, Notification):
        db.execute(delete(table).where(table.user_id == user.id))
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.full_name = None
    user.password_hash = "!"  # Matches no password.
    user.role = UserRole.USER
    user.token_version += 1
    user.reset_code_hash = user.reset_code_expires_at = None
    user.deleted_at = datetime.now(UTC)
    db.commit()
    for key in photos:
        try:
            path = stored_file(key)
            if path is None:
                logger.warning("A photo of a deleted account was not on disk")
            else:
                path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove a photo of a deleted account")
