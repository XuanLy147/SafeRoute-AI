"""Real PostgreSQL/PostGIS HTTP integration, with explicit upstream fault injection."""

import io
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.entities import AiDetection, Report, ReportImage, ReviewLog, User, UserRole
from app.modules.routing.osrm_adapter import OsrmRoutesAdapter
from tests.test_risk_postgis_live import insert_reports, route


@pytest.fixture
def http(db, monkeypatch, tmp_path):
    monkeypatch.setenv("ROUTING_PROVIDER", "osrm")
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    previous = app.dependency_overrides.copy()

    def override():
        try:
            yield db
        except Exception:
            db.rollback()
            raise

    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous)


def account(http, email="integration@example.com"):
    res = http.post(
        "/api/v1/auth/register", json={"email": email, "password": "fixture-password", "full_name": "Test User"}
    )
    assert res.status_code == 200, res.text
    return res.json(), {"Authorization": "Bearer " + res.json()["access_token"]}


def png(fmt="PNG"):
    out = io.BytesIO()
    Image.new("RGB", (24, 24), (80, 80, 80)).save(out, format=fmt)
    return out.getvalue()


@pytest.mark.parametrize(
    "fmt,mime,suffix", [("PNG", "image/png", ".png"), ("JPEG", "image/jpeg", ".jpg"), ("WEBP", "image/webp", ".webp")]
)
def test_private_image_format_ownership_and_content(http, db, fmt, mime, suffix):
    user, headers = account(http)
    content = png(fmt)
    uploaded = http.post("/api/v1/images", headers=headers, files={"file": ("wrong.exe", content, mime)})
    assert uploaded.status_code == 200
    data = uploaded.json()
    row = db.scalar(select(ReportImage).where(ReportImage.owner_id == user["user_id"]))
    assert row.object_key.endswith(suffix) and row.mime == mime
    got = http.get(data["url"], headers=headers)
    # Stored copy is re-encoded without metadata: same format and size, new bytes.
    assert got.status_code == 200
    stored = Image.open(io.BytesIO(got.content))
    assert stored.format == fmt and stored.size == (24, 24)
    assert got.headers["content-type"] == mime
    assert got.headers["cache-control"] == "private, no-store"
    assert http.get(data["url"]).status_code == 401
    _, other = account(http, "stranger@example.com")
    assert http.get(data["url"], headers=other).status_code == 403
    assert http.get("/uploads/" + row.object_key, headers=headers).status_code == 404
    result = http.post(
        "/api/v1/reports",
        headers=other,
        json={"image_id": data["image_id"], "latitude": 10, "longitude": 106, "category_user": "D40"},
    )
    assert result.status_code == 403


def test_auth_db_roles_deleted_user_and_forged_role(http, db):
    user, headers = account(http)
    forged = create_access_token({"sub": str(user["user_id"]), "role": "ADMIN"})
    assert http.get("/api/v1/review/queue", headers={"Authorization": "Bearer " + forged}).status_code == 403
    db.get(User, user["user_id"]).role = UserRole.REVIEWER
    db.flush()
    assert http.get("/api/v1/review/queue", headers=headers).status_code == 200
    db.get(User, user["user_id"]).role = UserRole.USER
    db.flush()
    assert http.get("/api/v1/review/queue", headers=headers).status_code == 403
    db.delete(db.get(User, user["user_id"]))
    db.flush()
    assert http.get("/api/v1/auth/me", headers=headers).status_code == 401


@pytest.mark.parametrize(
    "path,method,payload",
    [
        ("/api/v1/auth/me", "get", None),
        ("/api/v1/auth/login", "post", {"email": "a@example.com", "password": "test-password"}),
        ("/api/v1/auth/register", "post", {"email": "a@example.com", "password": "test-password"}),
        ("/api/v1/reports", "get", None),
    ],
)
def test_database_failure_never_returns_fake_success(http, path, method, payload):
    broken = Mock()
    failure = OperationalError("synthetic", {}, RuntimeError("secret-db-password"))
    broken.get.side_effect = failure
    broken.query.side_effect = failure
    app.dependency_overrides[get_db] = lambda: broken
    headers = {"Authorization": "Bearer " + create_access_token({"sub": "1", "role": "ADMIN"})}
    kwargs = {"headers": headers}
    if payload is not None:
        kwargs["json"] = payload
    result = getattr(http, method)(path, **kwargs)
    assert result.status_code == 503
    assert "secret-db-password" not in result.text


def test_report_confirmed_detections_audit_and_transaction(http, db, monkeypatch):
    user, headers = account(http)
    detection = {"class_code": "D40", "confidence": 0.8, "bbox": [0.1, 0.2, 0.6, 0.7]}
    payload = {"latitude": 10.005, "longitude": 106, "category_user": "Repair", "ai_detections": [detection]}
    created = http.post("/api/v1/reports", headers=headers, json=payload)
    assert created.status_code == 201
    id_ = created.json()["id"]
    assert db.scalar(select(func.count()).select_from(AiDetection)) == 1
    detail = http.get(f"/api/v1/reports/{id_}").json()
    assert detail["ai_detections"] == [detection]
    assert detail["model_version"] == "USER_CONFIRMED"
    assert detail["created_at"] == detail["observed_at"]
    own_vote = http.post(f"/api/v1/reports/{id_}/votes", headers=headers, json={"vote_type": "OPPOSE"})
    assert own_vote.status_code == 403
    _, voter = account(http, "voter@example.com")
    for vote in ("OPPOSE", "SUPPORT"):
        response = http.post(f"/api/v1/reports/{id_}/votes", headers=voter, json={"vote_type": vote})
        assert response.status_code == (201 if vote == "OPPOSE" else 409)
    assert db.get(Report, id_).status.value == "PENDING_VERIFICATION"
    db.get(User, user["user_id"]).role = UserRole.REVIEWER
    db.flush()
    rejection = {"status": "REJECTED", "reason": "Test rejection"}
    assert http.patch(f"/api/v1/reports/{id_}/status", headers=headers, json=rejection).status_code == 403
    reviewer, review = account(http, "reviewer@example.com")
    db.get(User, reviewer["user_id"]).role = UserRole.REVIEWER
    db.flush()
    response = http.patch(f"/api/v1/reports/{id_}/status", headers=review, json=rejection)
    assert response.status_code == 200
    assert (
        http.patch(
            f"/api/v1/reports/{id_}/status", headers=review, json={"status": "VERIFIED", "reason": "Repeat review"}
        ).status_code
        == 409
    )
    assert http.get("/api/v1/reports?status=REJECTED").json() == []
    assert http.get(f"/api/v1/reports/{id_}").status_code == 404  # rejected: not public
    detail = http.get(f"/api/v1/reports/{id_}", headers=headers).json()
    assert detail["audit_logs"][0]["new_status"] == "REJECTED"
    assert db.scalar(select(func.count()).select_from(ReviewLog)) == 1


COMPARE = {"origin": {"latitude": 10, "longitude": 106}, "destination": {"latitude": 10.01, "longitude": 106}}


def provide(monkeypatch, *candidates):
    from app.modules.routing.polyline import encode_polyline

    for candidate in candidates:
        candidate.polyline = encode_polyline(candidate.coordinates)
    monkeypatch.setattr(OsrmRoutesAdapter, "compute_routes", lambda *a, **kw: list(candidates))


@pytest.mark.parametrize("environment", ["development", "production"])
def test_every_environment_recommends_by_recorded_hazards(http, db, monkeypatch, environment):
    monkeypatch.setattr(settings, "ENVIRONMENT", environment)
    insert_reports(db)
    far = route("far", 106.01)
    far.duration_seconds = 70  # Slower, yet within the 20% detour limit.
    near = route("near", 106)
    provide(monkeypatch, near, far)
    data = http.post("/api/v1/routes/compare", json=COMPARE).json()
    assert [(r["id"], r["risk"]["score"]) for r in data["routes"]] == [("near", 6), ("far", 0)]
    assert data["risk_assessment_status"] == "AVAILABLE"
    assert data["risk_policy_status"] == "EXPERIMENTAL"
    assert data["recommendation_basis"] == "SAFETY_LOWEST_RISK"
    assert data["recommended_route_id"] == "far"
    hazards = data["routes"][0]["nearby_hazards"]
    # The verified and the pending report are one pothole.
    assert len(hazards) == 1 and hazards[0]["status"] == "VERIFIED" and len(hazards[0]["source_report_ids"]) == 2


def test_failed_hazard_lookup_keeps_routes_and_never_claims_low_risk(http, monkeypatch):
    provide(monkeypatch, route("a", 106), route("b", 106.01))
    monkeypatch.setattr("app.modules.routing.router.attach_route_hazards", Mock(side_effect=RuntimeError("db")))
    data = http.post("/api/v1/routes/compare", json=COMPARE).json()
    assert data["risk_assessment_status"] == "UNAVAILABLE"
    assert data["recommendation_basis"] == "DURATION_ETA_ONLY"
    assert all(r["risk"] is None and r["nearby_hazards"] is None for r in data["routes"])


def test_truncated_image_and_storage_failure(http, monkeypatch):
    _, headers = account(http)
    for content, mime in [(png()[:-12], "image/png"), (png(), "image/jpeg")]:
        result = http.post("/api/v1/images", headers=headers, files={"file": ("x.png", content, mime)})
        assert result.status_code == 400
    from pathlib import Path

    monkeypatch.setattr(Path, "mkdir", Mock(side_effect=OSError("private path")))
    result = http.post("/api/v1/images", headers=headers, files={"file": ("x.png", png(), "image/png")})
    assert result.status_code == 503 and "private path" not in result.text


def test_failed_report_commit_rolls_back_all_rows(http, db, monkeypatch):
    _, headers = account(http)
    before = db.scalar(select(func.count()).select_from(Report))
    monkeypatch.setattr(db, "commit", Mock(side_effect=OperationalError("write", {}, RuntimeError("fault"))))
    result = http.post(
        "/api/v1/reports", headers=headers, json={"latitude": 10, "longitude": 106, "category_user": "D40"}
    )
    assert result.status_code == 503
    assert db.scalar(select(func.count()).select_from(Report)) == before


def test_review_audit_is_atomic_on_commit_failure(http, db, monkeypatch):
    user, headers = account(http)
    created = http.post(
        "/api/v1/reports", headers=headers, json={"latitude": 10, "longitude": 106, "category_user": "D40"}
    )
    assert created.status_code == 201
    id_ = created.json()["id"]
    reviewer, review = account(http, "atomic-reviewer@example.com")
    db.get(User, reviewer["user_id"]).role = UserRole.REVIEWER
    db.commit()
    monkeypatch.setattr(db, "commit", Mock(side_effect=OperationalError("write", {}, RuntimeError("fault"))))
    result = http.patch(
        f"/api/v1/reports/{id_}/status", headers=review, json={"status": "VERIFIED", "reason": "Synthetic review"}
    )
    assert result.status_code == 503
    db.expire_all()
    assert db.get(Report, id_).status.value == "PENDING_VERIFICATION"
    assert db.scalar(select(func.count()).select_from(ReviewLog).where(ReviewLog.report_id == id_)) == 0


def test_actual_commits_survive_new_http_client_and_db_connection(monkeypatch, tmp_path):
    import os

    from sqlalchemy.engine import make_url

    from app.db.session import SessionLocal, engine

    url = os.environ.get("SAFEROUTE_TEST_DATABASE_URL", "")
    assert (make_url(url).database or "").startswith("saferoute_test_")
    assert get_db not in app.dependency_overrides
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    with TestClient(app) as client:
        user, headers = account(client, "restart-check@example.com")
        uploaded = client.post("/api/v1/images", headers=headers, files={"file": ("road.png", png(), "image/png")})
        assert uploaded.status_code == 200
        report = client.post(
            "/api/v1/reports",
            headers=headers,
            json={
                "latitude": 20,
                "longitude": 105,
                "category_user": "D10",
                "image_id": uploaded.json()["image_id"],
                "description": "restart-proof synthetic record",
            },
        )
        assert report.status_code == 201
        id_ = report.json()["id"]
        reviewer, review = account(client, "restart-reviewer@example.com")
        assert (
            client.post(f"/api/v1/reports/{id_}/votes", headers=review, json={"vote_type": "UNSURE"}).status_code
            == 201
        )
    with SessionLocal.begin() as session:
        session.get(User, reviewer["user_id"]).role = UserRole.REVIEWER
    with TestClient(app) as client:
        assert (
            client.patch(
                f"/api/v1/reports/{id_}/status",
                headers=review,
                json={"status": "VERIFIED", "reason": "Durability fixture"},
            ).status_code
            == 200
        )
    engine.dispose()
    with SessionLocal() as session:
        assert session.get(Report, id_).status.value == "VERIFIED"
        assert session.scalar(select(ReviewLog).where(ReviewLog.report_id == id_)) is not None
    with TestClient(app) as restarted:
        login = restarted.post(
            "/api/v1/auth/login", json={"email": "restart-check@example.com", "password": "fixture-password"}
        )
        assert login.status_code == 200
        detail = restarted.get(f"/api/v1/reports/{id_}").json()
        assert detail["votes"]["unsure"] == 1 and detail["status"] == "VERIFIED"
        assert (
            restarted.get(
                detail["image_url"], headers={"Authorization": "Bearer " + login.json()["access_token"]}
            ).status_code
            == 200
        )


def test_map_bounds_and_rejected_filter(http, db):
    insert_reports(db)
    near = http.get("/api/v1/reports?west=105.99&east=106.01&south=10&north=10.01")
    assert near.status_code == 200
    assert len(near.json()) == 2
    assert all(r["status"] != "REJECTED" for r in near.json())
    assert http.get("/api/v1/reports?west=100&east=101&south=10&north=11").json() == []
    assert http.get("/api/v1/reports?west=106").status_code == 422
    assert len(http.get("/api/v1/reports?limit=1").json()) == 1


def test_http_review_changes_next_assessment_consistently(http, db, monkeypatch):
    insert_reports(db)
    from app.models.entities import ReportStatus
    from app.modules.routing.polyline import encode_polyline
    candidate=route("only",106)
    candidate.polyline=encode_polyline(candidate.coordinates)
    monkeypatch.setattr(OsrmRoutesAdapter,"compute_routes",lambda *a,**kw:[candidate])
    payload={"origin":{"latitude":10,"longitude":106},"destination":{"latitude":10.01,"longitude":106}}
    first=http.post("/api/v1/routes/compare",json=payload).json()["routes"][0]
    assert first["risk"]["score"]==6
    for report in db.scalars(select(Report)):
        report.status=ReportStatus.REJECTED
    db.flush()
    second=http.post("/api/v1/routes/compare",json=payload).json()["routes"][0]
    assert second["nearby_hazards"]==[]
    assert second["risk"]["score"]==0
    assert second["risk"]["hazards_count"]==0
    assert sum(second["severity_counts"].values())==0
