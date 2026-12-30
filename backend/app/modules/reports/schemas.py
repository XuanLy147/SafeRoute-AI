from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from app.models.entities import ReportStatus
from app.modules.ai.schemas import DetectionItem

# What a report may be about. Every one has a scoring weight (routing/evidence_scoring.py).
CATEGORIES = ("D00", "D10", "D20", "D40", "Repair", "Nứt đường", "Ngập nước", "Vật cản", "Đường gồ ghề")
_CANONICAL = {c.casefold(): c for c in CATEGORIES} | {"ổ gà": "D40"}
MAX_QUEUED = timedelta(days=7)


def canonical_category(value: str) -> str | None:
    return _CANONICAL.get(value.strip().casefold())


class ReportCreateRequest(BaseModel):
    client_request_id: UUID | None = Field(
        None, description="Mã do client tạo. Gửi lại cùng mã sẽ nhận lại đúng báo cáo đã lưu, không tạo bản trùng."
    )
    observed_at: AwareDatetime | None = Field(
        None, description="Thời điểm ghi nhận khi báo cáo được gửi muộn (mất mạng), tối đa 7 ngày trước."
    )
    ai_detections: list[DetectionItem] | None = Field(None, max_length=100)
    model_version: str | None = Field(None, max_length=100)
    image_id: str | None = Field(None, description="UUID của ảnh đã tải lên qua POST /api/v1/images")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Vĩ độ (WGS84), ví dụ: 10.762622")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Kinh độ (WGS84), ví dụ: 106.660172")
    category_user: str = Field(
        ..., max_length=50, description="Loại hư hỏng do người dùng xác nhận: " + ", ".join(CATEGORIES)
    )
    severity: Literal["LOW", "MEDIUM", "HIGH"] = Field("MEDIUM", description="Mức độ nguy cơ: LOW, MEDIUM, HIGH")
    description: str | None = Field(None, max_length=2000, description="Mô tả chi tiết tình trạng đường")

    @field_validator("category_user")
    @classmethod
    def known_category(cls, value):
        canonical = canonical_category(value)
        if canonical is None:
            raise ValueError("Loại hư hỏng không hợp lệ. Chọn một trong: " + ", ".join(CATEGORIES))
        return canonical

    @field_validator("observed_at")
    @classmethod
    def recent_observation(cls, value):
        if value is None:
            return None
        now = datetime.now(UTC)
        if value < now - MAX_QUEUED:
            raise ValueError("Thời điểm ghi nhận phải trong 7 ngày gần đây")
        return min(value, now)  # A phone clock that runs fast must not lose the report.


class VotesSummary(BaseModel):
    support: int = 0
    oppose: int = 0
    unsure: int = 0
    total: int = 0


class ReportItemResponse(BaseModel):
    id: int
    # Submitter account id: only for the submitter and for REVIEWER/ADMIN, otherwise null.
    user_id: int | None = None
    # True when the signed-in viewer sent this report (no self-vote, no self-review).
    is_mine: bool = False
    category_user: str
    status: ReportStatus
    severity: str
    latitude: float
    longitude: float
    created_at: datetime | None = None
    observed_at: datetime
    description: str | None = None
    image_url: str | None = None
    # Life cycle: when someone last confirmed it, what users see now, and whether it left the map.
    last_confirmed_at: datetime | None = None
    still_there_count: int = 0
    fixed_count: int = 0
    is_expired: bool = False
    votes: VotesSummary = VotesSummary()
    # Các trường tương thích trực tiếp với Android Retrofit DTO của TV2
    support_votes: int = 0
    oppose_votes: int = 0
    unsure_votes: int = 0

    @model_validator(mode="after")
    def sync_vote_counts(self):
        self.created_at = self.observed_at
        if self.votes:
            if self.support_votes == 0 and self.votes.support > 0:
                self.support_votes = self.votes.support
            if self.oppose_votes == 0 and self.votes.oppose > 0:
                self.oppose_votes = self.votes.oppose
            if self.unsure_votes == 0 and self.votes.unsure > 0:
                self.unsure_votes = self.votes.unsure
        return self


class ReportDetailResponse(ReportItemResponse):
    ai_detections: list[dict[str, object]] = []
    audit_logs: list[dict[str, object]] = []
    model_version: str | None = None
    images: list[dict[str, str]] = []
    ai_predictions: list[dict[str, object]] = []
    server_detections: list[dict[str, object]] | None = None
    server_model_version: str | None = None
    review_logs: list[dict[str, object]] = []


class ConditionRequest(BaseModel):
    state: Literal["STILL_THERE", "FIXED"]


class ConditionResponse(BaseModel):
    state: Literal["STILL_THERE", "FIXED"] | None
    still_there_count: int
    fixed_count: int
    last_confirmed_at: datetime | None
