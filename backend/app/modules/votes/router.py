from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.security import get_current_user, is_reviewer
from app.db.session import get_db
from app.models.entities import CommunityVote, Report, ReportStatus, User
from app.modules.votes.schemas import MyVoteResponse, VoteCreateRequest, VoteResponse

router = APIRouter(responses=error_responses(401, 403, 404, 409, 503))

# Lưu trữ votes in-memory cho testing độc lập


@router.post(
    "/{report_id}/votes",
    response_model=VoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Góp ý cộng đồng cho một báo cáo",
    description="Người dùng gửi ý kiến SUPPORT, OPPOSE hoặc UNSURE. Mỗi người chỉ được vote 1 lần trên 1 report (tránh spam 409 Conflict).",
)
def create_vote(
    report_id: int,
    request: VoteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(UTC)

    # 1. Thử ghi nhận trên database
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Không tìm thấy báo cáo để góp ý.")
    if report.status == ReportStatus.REJECTED and report.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy báo cáo để góp ý.")
    if report.user_id == current_user.id:
        raise HTTPException(status_code=403, detail="Không thể bình chọn cho báo cáo của chính mình.")
    if report.status != ReportStatus.PENDING_VERIFICATION:
        # Votes help reviewers decide; once decided they no longer change anything.
        raise HTTPException(status_code=409, detail="Báo cáo đã có quyết định kiểm duyệt; không nhận thêm bình chọn.")
    # Kiểm tra vote trùng
    existing_vote = (
        db.query(CommunityVote)
        .filter(
            CommunityVote.report_id == report_id,
            CommunityVote.user_id == current_user.id,
        )
        .first()
    )
    if existing_vote:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bạn đã đóng góp ý kiến cho báo cáo này rồi. Không thể vote nhiều lần.",
        )
    vote = CommunityVote(
        report_id=report_id,
        user_id=current_user.id,
        vote=request.vote,
        note=request.note,
        created_at=now,
    )
    db.add(vote)
    db.commit()
    db.refresh(vote)
    return VoteResponse(
        id=vote.id,
        report_id=vote.report_id,
        user_id=vote.user_id,
        vote=vote.vote,
        note=vote.note,
        created_at=vote.created_at,
    )


@router.get("/{report_id}/votes/mine", response_model=MyVoteResponse)
def my_vote(report_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    # Same rule as the report itself: a rejected one exists only for its sender and reviewers.
    if report is None or (
        report.status == ReportStatus.REJECTED and report.user_id != current_user.id and not is_reviewer(current_user)
    ):
        raise HTTPException(404, "Report not found")
    vote = db.query(CommunityVote).filter(
        CommunityVote.report_id == report_id, CommunityVote.user_id == current_user.id
    ).first()
    return {"vote": vote.vote.value if vote else None}
