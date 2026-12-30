import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.security import require_role
from app.core.validation import Offset
from app.db.session import get_db
from app.models.entities import RoleAudit, User, UserRole
from app.modules.admin.schemas import (
    ResetCodeResponse,
    RoleAuditResponse,
    RoleChangeRequest,
    RoleChangeResponse,
    UserSummary,
)
from app.modules.auth.account import ADMIN_LOCK, issue_reset_code

router = APIRouter(responses=error_responses(401, 403, 404, 409, 503))
admin_only = require_role([UserRole.ADMIN])
logger = logging.getLogger(__name__)


@router.get("/users", response_model=list[UserSummary])
def list_users(
    q: str = Query("", max_length=200),
    offset: Offset = 0,
    limit: int = Query(30, ge=1, le=100),
    actor: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    stmt = select(User).where(User.deleted_at.is_(None))
    if q.strip():
        # Treat search input as literal text, not SQL wildcard patterns.
        value = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(
            or_(User.email.ilike(f"%{value}%", escape="\\"), User.full_name.ilike(f"%{value}%", escape="\\"))
        )
    return db.scalars(stmt.order_by(User.id).offset(offset).limit(limit)).all()


@router.patch("/users/{user_id}/role", response_model=RoleChangeResponse)
def change_role(
    user_id: int, request: RoleChangeRequest, actor: User = Depends(admin_only), db: Session = Depends(get_db)
):
    # Serialize role mutations so concurrent demotions cannot remove the final admin.
    db.execute(text(ADMIN_LOCK))
    db.refresh(actor)
    if actor.role != UserRole.ADMIN:
        raise HTTPException(403, "Administrator permission has changed", headers={"X-SafeRoute-Role-Refresh": "required"})
    target = db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)).with_for_update())
    if target is None:
        raise HTTPException(404, "User not found")
    if target.role != request.expected_role:
        raise HTTPException(409, "Role changed; reload before trying again")
    if target.role == request.role:
        raise HTTPException(409, "This role is already assigned")
    if target.id == actor.id:
        raise HTTPException(409, "Administrators cannot change their own role")
    log = RoleAudit(
        actor_id=actor.id, user_id=target.id, from_role=target.role, to_role=request.role, reason=request.reason
    )
    target.role = request.role
    db.add(log)
    db.commit()
    db.refresh(target)
    db.refresh(log)
    return RoleChangeResponse(user=UserSummary.model_validate(target), audit_id=log.id)


@router.post(
    "/users/{user_id}/reset-code",
    response_model=ResetCodeResponse,
    summary="Cấp mã đặt lại mật khẩu",
    description=(
        "Dùng khi người dùng quên mật khẩu (hệ thống không gửi email). Mã chỉ hiện một lần, dùng một lần, hiệu lực "
        "30 phút; mã mới thay mã cũ. Quản trị viên phải tự xác nhận đúng người trước khi đưa mã."
    ),
)
def create_reset_code(user_id: int, actor: User = Depends(admin_only), db: Session = Depends(get_db)):
    if user_id == actor.id:
        raise HTTPException(409, "Use change-password for your own account")
    target = db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)).with_for_update())
    if target is None:
        raise HTTPException(404, "User not found")
    code, expires_at = issue_reset_code(target)
    db.commit()
    logger.info("Admin %s issued a password reset code for user %s", actor.id, user_id)
    return ResetCodeResponse(code=code, expires_at=expires_at)


@router.get("/role-audit", response_model=list[RoleAuditResponse])
def role_audit(
    user_id: int | None = None,
    offset: Offset = 0,
    limit: int = Query(30, ge=1, le=100),
    actor: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    stmt = select(RoleAudit)
    if user_id is not None:
        stmt = stmt.where(RoleAudit.user_id == user_id)
    return db.scalars(stmt.order_by(RoleAudit.id.desc()).offset(offset).limit(limit)).all()
