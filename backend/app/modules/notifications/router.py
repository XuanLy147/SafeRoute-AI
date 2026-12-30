"""In-app notifications. The app asks when it opens; no push service, so no cost."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.security import get_current_user
from app.core.validation import Offset
from app.db.session import get_db
from app.models.entities import Notification, Report, User

router = APIRouter(responses=error_responses(401, 503))


class NotificationItem(BaseModel):
    id: int
    report_id: int
    kind: Literal["VERIFIED", "REJECTED", "RESOLVED"]
    category_user: str
    created_at: datetime
    read: bool


class NotificationList(BaseModel):
    unread: int
    items: list[NotificationItem]


@router.get("", response_model=NotificationList, summary="Thông báo về báo cáo của tôi")
def list_notifications(
    limit: int = Query(50, ge=1, le=100),
    offset: Offset = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    unread = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
    )
    rows = db.execute(
        select(Notification, Report.category_user)
        .join(Report, Report.id == Notification.report_id)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return NotificationList(
        unread=unread,
        items=[
            NotificationItem(
                id=n.id, report_id=n.report_id, kind=n.kind, category_user=category,
                created_at=n.created_at, read=n.read_at is not None,
            )
            for n, category in rows
        ],
    )


class ReadResponse(BaseModel):
    unread: int


@router.post("/read", response_model=ReadResponse, summary="Đánh dấu đã đọc")
def mark_read(
    up_to: int = Query(..., ge=1, le=2_147_483_647, description="Highest notification id the user has seen"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.id <= up_to, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return ReadResponse(
        unread=db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        )
    )
