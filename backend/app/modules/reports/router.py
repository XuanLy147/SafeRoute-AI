import json
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from geoalchemy2 import Geometry
from sqlalchemy import cast, func
from sqlalchemy.orm import Session, selectinload

from app.core.errors import error_responses
from app.core.security import get_current_user, get_optional_user, is_reviewer
from app.db.geo import make_point, point_to_coords
from app.db.session import get_db
from app.models.entities import AiDetection, AiPrediction, Report, ReportStatus, User, VoteType
from app.modules.ai.verification import CLIENT, SERVER, verify_report_photo
from app.modules.images.router import find_image
from app.modules.images.service import image_url as private_image_url
from app.modules.reports.schemas import (
    ReportCreateRequest,
    ReportDetailResponse,
    ReportItemResponse,
    VotesSummary,
)

router = APIRouter(responses=error_responses(400, 401, 403, 404, 409, 503))

# Images and votes are read for every listed report; load them in two batched queries
# instead of two queries per report.
LIST_LOADS = (selectinload(Report.images), selectinload(Report.votes))


def _get_votes_summary(report, memory_item=None) -> VotesSummary:
    if hasattr(report, "votes") and report.votes:
        sup = sum(1 for v in report.votes if v.vote == VoteType.SUPPORT)
        opp = sum(1 for v in report.votes if v.vote == VoteType.OPPOSE)
        uns = sum(1 for v in report.votes if v.vote == VoteType.UNSURE)
        return VotesSummary(support=sup, oppose=opp, unsure=uns, total=len(report.votes))
    return VotesSummary()


def report_item(r: Report, viewer: User | None = None, model=ReportItemResponse, **extra):
    """One serializer for every report list. The submitter's account id is shown only
    to that submitter and to reviewers; the public sees the report, not who sent it."""
    mine = viewer is not None and viewer.id == r.user_id
    lat, lon = point_to_coords(r.location)
    return model(
        id=r.id,
        user_id=r.user_id if (mine or is_reviewer(viewer)) else None,
        is_mine=mine,
        category_user=r.category_user,
        status=r.status,
        severity=r.severity,
        latitude=lat,
        longitude=lon,
        observed_at=r.observed_at,
        description=r.description,
        image_url=private_image_url(r.images[0].object_key) if r.images else None,
        votes=_get_votes_summary(r),
        **extra,
    )


@router.post(
    "",
    response_model=ReportItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo báo cáo nguy cơ mặt đường mới",
    description="Gửi báo cáo kèm GPS và loại hư hỏng. Trạng thái ban đầu BẮT BUỘC là PENDING_VERIFICATION.",
)
def create_report(
    request: ReportCreateRequest,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(UTC)
    report = Report(
        user_id=current_user.id,
        category_user=request.category_user,
        status=ReportStatus.PENDING_VERIFICATION,
        severity=request.severity,
        location=make_point(request.longitude, request.latitude),
        observed_at=now,
        description=request.description,
    )
    db.add(report)
    db.flush()
    image_url = None
    if request.image_id:
        rep_img = find_image(db, request.image_id)
        if rep_img.owner_id != current_user.id:
            raise HTTPException(403, "Cannot attach another user's image")
        if rep_img.report_id is not None:
            raise HTTPException(409, "Image already attached")
        rep_img.report_id = report.id
        image_url = private_image_url(rep_img.object_key)
    if request.ai_detections is not None:
        prediction = AiPrediction(
            report_id=report.id, model_version=request.model_version or "USER_CONFIRMED", source=CLIENT
        )
        db.add(prediction)
        db.flush()
        for detection in request.ai_detections:
            db.add(
                AiDetection(
                    prediction_id=prediction.id,
                    class_code=detection.class_code,
                    confidence=detection.confidence,
                    bbox_xyxy=json.dumps(detection.bbox),
                )
            )
    db.commit()
    db.refresh(report)
    if image_url is not None:
        # After the response: the server's own model looks at the stored photo.
        background.add_task(verify_report_photo, report.id)
    lat, lon = point_to_coords(report.location)
    if lat == 0.0 and lon == 0.0:
        lat, lon = request.latitude, request.longitude
    return ReportItemResponse(
        id=report.id,
        user_id=report.user_id,
        is_mine=True,
        category_user=report.category_user,
        status=report.status,
        severity=report.severity,
        latitude=lat,
        longitude=lon,
        observed_at=report.observed_at,
        description=report.description,
        image_url=image_url,
        votes=VotesSummary(),
    )


@router.get(
    "",
    response_model=list[ReportItemResponse],
    summary="Lấy danh sách báo cáo công khai trên bản đồ",
    description="Mặc định LOẠI BỎ hoàn toàn các báo cáo bị REJECTED khỏi bản đồ chung. Có hỗ trợ lọc theo trạng thái và khu vực.",
)
def get_reports(
    status_filter: ReportStatus | None = Query(None, alias="status", description="Lọc theo trạng thái"),
    category: str | None = Query(None, description="Lọc theo mã hư hỏng"),
    west: float | None = Query(None, ge=-180, le=180),
    south: float | None = Query(None, ge=-90, le=90),
    east: float | None = Query(None, ge=-180, le=180),
    north: float | None = Query(None, ge=-90, le=90),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    # QUY TẮC CỐT LÕI: Không trả về REJECTED trên bản đồ công khai, kể cả khi lọc theo status.
    query = db.query(Report).options(*LIST_LOADS).filter(Report.status != ReportStatus.REJECTED)
    if status_filter:
        query = query.filter(Report.status == status_filter)
    if category:
        query = query.filter(Report.category_user == category)
    bounds = (west, south, east, north)
    if any(v is not None for v in bounds):
        if any(v is None for v in bounds) or west >= east or south >= north:
            raise HTTPException(422, "Require west < east and south < north; all four bounds required")
        query = query.filter(
            func.ST_Intersects(
                cast(Report.location, Geometry("POINT", srid=4326)),
                func.ST_MakeEnvelope(west, south, east, north, 4326),
            )
        )
    reports = query.order_by(Report.observed_at.desc(), Report.id.desc()).offset(offset).limit(limit).all()
    return [report_item(r, viewer) for r in reports]


@router.get(
    "/mine",
    response_model=list[ReportItemResponse],
    summary="Lấy danh sách báo cáo của tôi",
    description="Lịch sử báo cáo do chính người dùng hiện tại gửi, mới nhất trước. Có phân trang.",
)
def get_my_reports(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reports = (
        db.query(Report)
        .options(*LIST_LOADS)
        .filter(Report.user_id == current_user.id)
        .order_by(Report.observed_at.desc(), Report.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [report_item(r, current_user) for r in reports]


@router.get(
    "/{report_id}",
    response_model=ReportDetailResponse,
    summary="Chi tiết một báo cáo nguy cơ",
    description=(
        "Chi tiết báo cáo, nhãn, bình chọn và lịch sử kiểm duyệt. Báo cáo REJECTED chỉ người gửi và "
        "REVIEWER/ADMIN xem được. Danh tính người gửi và người duyệt chỉ hiện cho REVIEWER/ADMIN."
    ),
)
def get_report_detail(
    report_id: int,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id).first()
    mine = viewer is not None and r is not None and viewer.id == r.user_id
    if not r or (r.status == ReportStatus.REJECTED and not (mine or is_reviewer(viewer))):
        raise HTTPException(status_code=404, detail="Không tìm thấy báo cáo yêu cầu.")
    staff = is_reviewer(viewer)
    client_predictions = [p for p in r.predictions if p.source != SERVER]
    server_prediction = next((p for p in r.predictions if p.source == SERVER), None)

    def detections(prediction):
        return [
            {"class_code": d.class_code, "confidence": d.confidence, "bbox": json.loads(d.bbox_xyxy)}
            for d in prediction.detections
        ]

    review_logs = [
        {
            "id": log.id,
            "actor_id": log.actor_id if staff else None,
            "from_status": log.from_status.value,
            "to_status": log.to_status.value,
            "reason": log.reason,
            "created_at": log.created_at.isoformat(),
        }
        for log in r.review_logs
    ]
    return report_item(
        r,
        viewer,
        model=ReportDetailResponse,
        images=[{"object_key": img.object_key, "url": private_image_url(img.object_key)} for img in r.images],
        ai_predictions=[
            {
                "model_version": p.model_version,
                "source": "SERVER" if p.source == SERVER else "USER_CONFIRMED",
                "detections": detections(p),
            }
            for p in r.predictions
        ],
        # What the submitter confirmed in the app (unchanged meaning for existing clients).
        ai_detections=[d for p in client_predictions for d in detections(p)],
        model_version=client_predictions[-1].model_version if client_predictions else None,
        # The server's own check of the stored photo: null if not run, [] if it found nothing.
        server_detections=detections(server_prediction) if server_prediction else None,
        server_model_version=server_prediction.model_version if server_prediction else None,
        audit_logs=[
            {
                "reviewer_id": str(log.actor_id) if staff else None,
                "old_status": log.from_status.value,
                "new_status": log.to_status.value,
                "reason": log.reason,
                "timestamp": log.created_at.isoformat(),
            }
            for log in r.review_logs
        ],
        review_logs=review_logs,
    )
