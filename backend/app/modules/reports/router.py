import json
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from geoalchemy2 import Geometry
from sqlalchemy import cast, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import error_responses
from app.core.rate_limit import reports_limit
from app.core.security import get_current_user, get_optional_user, is_reviewer, require_active
from app.db.geo import make_point, point_to_coords
from app.db.session import get_db
from app.models.entities import (
    AiDetection,
    AiPrediction,
    Report,
    ReportConditionCheck,
    ReportStatus,
    User,
    VoteType,
)
from app.modules.ai.verification import CLIENT, SERVER, verify_report_photo
from app.modules.images.router import find_image
from app.modules.images.service import image_url as private_image_url
from app.modules.reports.lifecycle import active_filter, is_expired, last_seen_column
from app.modules.reports.schemas import (
    ConditionRequest,
    ConditionResponse,
    ReportCreateRequest,
    ReportDetailResponse,
    ReportItemResponse,
    VotesSummary,
)

router = APIRouter(responses=error_responses(400, 401, 403, 404, 409, 503))

# Read for every listed report; load each in one batched query instead of one per report.
LIST_LOADS = (selectinload(Report.images), selectinload(Report.votes), selectinload(Report.condition_checks))


def _get_votes_summary(report, memory_item=None) -> VotesSummary:
    if hasattr(report, "votes") and report.votes:
        sup = sum(1 for v in report.votes if v.vote == VoteType.SUPPORT)
        opp = sum(1 for v in report.votes if v.vote == VoteType.OPPOSE)
        uns = sum(1 for v in report.votes if v.vote == VoteType.UNSURE)
        return VotesSummary(support=sup, oppose=opp, unsure=uns, total=len(report.votes))
    return VotesSummary()


def _condition_counts(r: Report) -> dict[str, int]:
    fixed = sum(c.state == "FIXED" for c in r.condition_checks)
    return {"fixed_count": fixed, "still_there_count": len(r.condition_checks) - fixed}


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
        last_confirmed_at=r.last_confirmed_at,
        **_condition_counts(r),
        is_expired=is_expired(r),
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
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(reports_limit),
):
    user_id = current_user.id
    request_id = str(request.client_request_id) if request.client_request_id else None

    def already_saved():
        if request_id is None:
            return None
        return db.query(Report).filter(Report.user_id == user_id, Report.client_request_id == request_id).first()

    if (saved := already_saved()) is not None:
        response.status_code = status.HTTP_200_OK
        return report_item(saved, current_user)
    require_active(db, user_id)
    now = datetime.now(UTC)
    report = Report(
        user_id=current_user.id,
        category_user=request.category_user,
        status=ReportStatus.PENDING_VERIFICATION,
        severity=request.severity,
        location=make_point(request.longitude, request.latitude),
        observed_at=request.observed_at or now,
        description=request.description,
        client_request_id=request_id,
    )
    db.add(report)
    try:
        db.flush()
    except IntegrityError:
        # The same request arrived twice at once and the other one won.
        db.rollback()
        if (saved := already_saved()) is None:
            raise
        response.status_code = status.HTTP_200_OK
        return report_item(saved, db.get(User, user_id))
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
    description=(
        "Báo cáo còn hiệu lực: đã xác minh trong 180 ngày hoặc đang chờ trong 30 ngày, tính từ lần ghi nhận "
        "hoặc xác nhận gần nhất. status=RESOLVED xem các chỗ đã sửa. REJECTED không bao giờ công khai."
    ),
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
    query = db.query(Report).options(*LIST_LOADS)
    if status_filter == ReportStatus.RESOLVED:
        query = query.filter(Report.status == ReportStatus.RESOLVED)
    else:
        query = query.filter(active_filter())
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
    # Same time as active_filter: a hazard confirmed today is as current as one reported today.
    reports = query.order_by(last_seen_column().desc(), Report.id.desc()).offset(offset).limit(limit).all()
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


def _condition(db: Session, report: Report, user: User) -> ConditionResponse:
    db.refresh(report)
    mine = next((c.state for c in report.condition_checks if c.user_id == user.id), None)
    return ConditionResponse(state=mine, last_confirmed_at=report.last_confirmed_at, **_condition_counts(report))


def _verified_report(db: Session, report_id: int, lock: bool = False) -> Report:
    query = db.query(Report).filter(Report.id == report_id, Report.status != ReportStatus.REJECTED)
    report = (query.with_for_update() if lock else query).first()
    if report is None:
        raise HTTPException(404, "Không tìm thấy báo cáo yêu cầu.")
    return report


@router.get("/{report_id}/condition", response_model=ConditionResponse, summary="Tình trạng hiện tại do người dùng ghi nhận")
def get_condition(report_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _condition(db, _verified_report(db, report_id), current_user)


@router.put(
    "/{report_id}/condition",
    response_model=ConditionResponse,
    summary="Cho biết chỗ hư hỏng vẫn còn hay đã sửa",
    description=(
        "Chỉ cho báo cáo VERIFIED. STILL_THERE giữ báo cáo trên bản đồ thêm 180 ngày; người gửi không tự xác nhận "
        "STILL_THERE cho báo cáo của mình. FIXED chỉ là ý kiến: REVIEWER/ADMIN mới chuyển sang RESOLVED."
    ),
)
def set_condition(
    report_id: int,
    request: ConditionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _verified_report(db, report_id, lock=True)
    if report.status != ReportStatus.VERIFIED:
        raise HTTPException(409, "Chỉ ghi nhận tình trạng cho báo cáo đã xác minh.")
    if request.state == "STILL_THERE" and report.user_id == current_user.id:
        raise HTTPException(403, "Không thể tự xác nhận báo cáo của chính mình.")
    now = datetime.now(UTC)
    check = next((c for c in report.condition_checks if c.user_id == current_user.id), None)
    if check is None:
        report.condition_checks.append(ReportConditionCheck(user_id=current_user.id, state=request.state, created_at=now))
    else:
        check.state, check.created_at = request.state, now
    # Recomputed, so changing the answer to FIXED also takes the confirmation back.
    report.last_confirmed_at = max(
        (c.created_at for c in report.condition_checks if c.state == "STILL_THERE"), default=None
    )
    db.commit()
    return _condition(db, report, current_user)
