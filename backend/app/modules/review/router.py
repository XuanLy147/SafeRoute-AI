from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.security import require_role
from app.core.validation import Offset
from app.db.session import get_db
from app.models.entities import (
    Notification,
    Report,
    ReportConditionCheck,
    ReportStatus,
    ReviewLog,
    User,
    UserRole,
)
from app.modules.reports.router import LIST_LOADS, report_item
from app.modules.reports.schemas import ReportItemResponse
from app.modules.review.schemas import ReviewResponse, ReviewStatusPatchRequest

router = APIRouter(responses=error_responses(400, 401, 403, 404, 409, 503))

# The only official transitions. Rejected and resolved reports are final.
TRANSITIONS = {
    ReportStatus.PENDING_VERIFICATION: {ReportStatus.VERIFIED, ReportStatus.REJECTED},
    ReportStatus.VERIFIED: {ReportStatus.RESOLVED},
}


@router.get(
    "/queue",
    response_model=list[ReportItemResponse],
    summary="Hàng đợi kiểm duyệt báo cáo",
    description="Chỉ dành cho vai trò REVIEWER hoặc ADMIN (USER gọi sẽ nhận mã lỗi 403 Forbidden). Trả về danh sách báo cáo đang ở trạng thái PENDING_VERIFICATION.",
)
def get_review_queue(
    limit: int = Query(100, ge=1, le=500),
    offset: Offset = 0,
    current_user: User = Depends(require_role([UserRole.REVIEWER, UserRole.ADMIN])),
    db: Session = Depends(get_db),
):
    pending_reports = (
        db.query(Report)
        .options(*LIST_LOADS)
        .filter(Report.status == ReportStatus.PENDING_VERIFICATION)
        .order_by(Report.observed_at.asc(), Report.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [report_item(r, current_user) for r in pending_reports]


@router.get(
    "/fixed-claims",
    response_model=list[ReportItemResponse],
    summary="Báo cáo được người dùng cho là đã sửa",
    description="Báo cáo VERIFIED có ít nhất một ý kiến FIXED, nhiều ý kiến nhất trước. Dành cho REVIEWER/ADMIN.",
)
def get_fixed_claims(
    limit: int = Query(100, ge=1, le=500),
    offset: Offset = 0,
    current_user: User = Depends(require_role([UserRole.REVIEWER, UserRole.ADMIN])),
    db: Session = Depends(get_db),
):
    claims = (
        db.query(ReportConditionCheck.report_id, func.count().label("n"))
        .filter(ReportConditionCheck.state == "FIXED")
        .group_by(ReportConditionCheck.report_id)
        .subquery()
    )
    reports = (
        db.query(Report)
        .options(*LIST_LOADS)
        .join(claims, claims.c.report_id == Report.id)
        .filter(Report.status == ReportStatus.VERIFIED)
        .order_by(claims.c.n.desc(), Report.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [report_item(r, current_user) for r in reports]


@router.patch(
    "/reports/{report_id}/status",
    response_model=ReviewResponse,
    summary="Xét duyệt báo cáo nguy cơ (Xác minh hoặc Từ chối)",
    description="Chỉ dành cho REVIEWER/ADMIN. PENDING_VERIFICATION → VERIFIED hoặc REJECTED; VERIFIED → RESOLVED (đã sửa). Bắt buộc có lý do, ghi vào nhật ký và báo cho người gửi.",
)
def review_report_status(
    report_id: int,
    request: ReviewStatusPatchRequest,
    current_user: User = Depends(require_role([UserRole.REVIEWER, UserRole.ADMIN])),
    db: Session = Depends(get_db),
):
    if request.status == ReportStatus.PENDING_VERIFICATION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Trạng thái kiểm duyệt chỉ có thể là 'VERIFIED', 'REJECTED' hoặc 'RESOLVED'.",
        )

    if not request.reason or len(request.reason.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Bắt buộc phải nhập lý do kiểm duyệt tối thiểu 5 ký tự để ghi vết audit log.",
        )

    now = datetime.now(UTC)

    # 1. Thử cập nhật trên DB
    report = db.query(Report).filter(Report.id == report_id).with_for_update().first()
    if not report:
        raise HTTPException(status_code=404, detail="Không tìm thấy báo cáo yêu cầu kiểm duyệt.")
    if request.status not in TRANSITIONS.get(report.status, set()):
        raise HTTPException(409, f"Report already reviewed: {report.status.value} cannot become {request.status.value}")
    if report.user_id == current_user.id:
        # Conflict of interest: a decision on one's own report must come from someone else.
        raise HTTPException(403, "Không thể tự duyệt báo cáo của chính mình.")
    # Authentication may precede a long wait for the report lock. Re-read the
    # actor under a shared row lock, held through commit, so a role revocation
    # cannot race the final permission check. Lock order: report, then actor;
    # role management locks users only and never waits on reports.
    actor = (
        db.query(User).filter(User.id == current_user.id)
        .populate_existing().with_for_update(read=True).first()
    )
    if actor is None or actor.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(403, "Review permission has changed",
                            headers={"X-SafeRoute-Role-Refresh": "required"})
    old_status = report.status
    report.status = request.status
    # Ghi log audit append-only
    log = ReviewLog(
        report_id=report.id,
        actor_id=current_user.id,
        from_status=old_status,
        to_status=request.status,
        reason=request.reason.strip(),
        created_at=now,
    )
    db.add(log)
    db.add(Notification(user_id=report.user_id, report_id=report.id, kind=request.status.value, created_at=now))
    db.commit()
    db.refresh(log)
    return ReviewResponse(
        report_id=report.id,
        status=report.status,
        actor_id=current_user.id,
        reason=request.reason.strip(),
        created_at=now,
    )
