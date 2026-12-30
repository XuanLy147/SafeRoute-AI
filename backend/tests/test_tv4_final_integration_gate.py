"""Final integration gates. Real PostGIS fixture; no replacement public API."""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import get_db
from app.main import app
from app.models.entities import CommunityVote, Report, ReportImage, ReviewLog, User, UserRole


@pytest.fixture
def http(db, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous)


def test_http_auth_image_report_vote_review_persisted(http, db):
    credentials = {"email": "tv4-gate@example.com", "password": "synthetic-test-password"}
    registration = http.post("/api/v1/auth/register", json=credentials)
    assert registration.status_code == 200
    user_id = registration.json()["user_id"]
    assert db.get(User, user_id).email == credentials["email"]
    login = http.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    from tests.test_tv345_integration import png as make_png

    png = make_png()
    uploaded = http.post("/api/v1/images", headers=headers, files={"file": ("fixture.png", png, "image/png")})
    assert uploaded.status_code == 200
    created = http.post(
        "/api/v1/reports",
        headers=headers,
        json={
            "latitude": 10.005,
            "longitude": 106,
            "category_user": "D40",
            "severity": "HIGH",
            "image_id": uploaded.json()["image_id"],
        },
    )
    assert created.status_code == 201
    id_ = created.json()["id"]
    persisted = db.get(Report, id_)
    assert persisted is not None and persisted.status.value == "PENDING_VERIFICATION"
    assert db.scalar(select(ReportImage).where(ReportImage.report_id == id_)) is not None
    decision = {"status": "VERIFIED", "reason": "Synthetic reviewer verification"}
    assert http.patch(f"/api/v1/reports/{id_}/status", headers=headers, json=decision).status_code == 403
    reviewer = User(
        email="tv4-reviewer@example.com",
        password_hash=get_password_hash("synthetic-review-password"),
        role=UserRole.REVIEWER,
    )
    db.add(reviewer)
    db.flush()
    review_login = http.post(
        "/api/v1/auth/login", json={"email": reviewer.email, "password": "synthetic-review-password"}
    )
    assert review_login.status_code == 200
    review_headers = {"Authorization": "Bearer " + review_login.json()["access_token"]}
    # The submitter cannot vote on their own report; another account can.
    assert http.post(f"/api/v1/reports/{id_}/votes", headers=headers, json={"vote": "SUPPORT"}).status_code == 403
    voted = http.post(f"/api/v1/reports/{id_}/votes", headers=review_headers, json={"vote": "SUPPORT"})
    assert voted.status_code in (200, 201)
    assert db.scalar(select(CommunityVote).where(CommunityVote.report_id == id_)) is not None
    reviewed = http.patch(f"/api/v1/reports/{id_}/status", headers=review_headers, json=decision)
    assert reviewed.status_code == 200
    db.expire_all()
    assert db.get(Report, id_).status.value == "VERIFIED"
    assert db.scalar(select(ReviewLog).where(ReviewLog.report_id == id_)) is not None
    detail = http.get(f"/api/v1/reports/{id_}")
    assert detail.status_code == 200 and detail.json()["status"] == "VERIFIED"
    # Uploaded PNG must not turn into an invented .jpg URL in the report DTO.
    assert created.json()["image_url"] == uploaded.json()["url"]


def test_routing_public_endpoint_is_wired(http):
    assert "/api/v1/routes/compare" in http.get("/api/v1/openapi.json").json()["paths"], (
        "BLOCKED: routing endpoint absent"
    )


def test_ai_inference_exception_not_successful_empty(monkeypatch):
    from app.modules.ai.service import YoloInferenceService

    # Fault injection into a ready model; not a live YOLO accuracy test.
    service = object.__new__(YoloInferenceService)
    service.model = Mock()
    service.model.predict.side_effect = RuntimeError("synthetic inference failure")
    service.checksum_valid = True
    service.model_version = "synthetic-ready"
    service.device = "cpu"
    fake_image = Mock()
    fake_image.open.return_value.convert.return_value = object()
    monkeypatch.setitem(sys.modules, "PIL", SimpleNamespace(Image=fake_image))
    with pytest.raises(HTTPException):
        service.predict(b"fixture")
