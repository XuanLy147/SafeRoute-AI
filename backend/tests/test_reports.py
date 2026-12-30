import io

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.models.entities import ReportStatus, UserRole

client = TestClient(app)

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\n\x00\x00\x00\n\x08\x02\x00\x00\x00"
    b"\x02PX\xea\x00\x00\x00\x16IDATx\x9cc\xfc\xff\xff?\x03n\xc0\x84G\x8ea\xe4J\x03\x00"
    b"\xa5\xe3\x03\x11\xc7z\x1cU\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.fixture
def user_auth_header():
    token = create_access_token(data={"sub": "1", "role": UserRole.USER.value, "email": "user@saferoute.ai"})
    return {"Authorization": f"Bearer {token}"}


def test_upload_image_invalid_mime_type_returns_400(user_auth_header):
    fake_txt_file = io.BytesIO(b"Hello world this is not an image")
    response = client.post(
        "/api/v1/images",
        files={"file": ("test.txt", fake_txt_file, "text/plain")},
        headers=user_auth_header,
    )
    assert response.status_code == 400
    assert "Invalid or truncated image" in response.json()["detail"]


def test_upload_image_magic_bytes_mismatch_returns_400(user_auth_header):
    # Gửi file text nhưng cố tình mạo danh header image/jpeg
    fake_jpg = io.BytesIO(b"echo rm -rf /")
    response = client.post(
        "/api/v1/images",
        files={"file": ("malicious.jpg", fake_jpg, "image/jpeg")},
        headers=user_auth_header,
    )
    assert response.status_code == 400
    assert "Invalid or truncated image" in response.json()["detail"]


def test_upload_image_success(user_auth_header):
    image_file = io.BytesIO(VALID_PNG_BYTES)
    response = client.post(
        "/api/v1/images",
        files={"file": ("valid.png", image_file, "image/png")},
        headers=user_auth_header,
    )
    assert response.status_code == 200
    data = response.json()
    assert "image_id" in data
    assert "url" in data
    assert data["mime"] == "image/png"


def test_create_report_default_status_is_pending_verification(user_auth_header):
    """
    Quy tắc bất biến: Mọi báo cáo mới tạo BẮT BUỘC mang trạng thái PENDING_VERIFICATION.
    """
    uploaded = client.post(
        "/api/v1/images", files={"file": ("fixture.png", VALID_PNG_BYTES, "image/png")}, headers=user_auth_header
    )
    assert uploaded.status_code == 200
    payload = {
        "latitude": 10.762622,
        "longitude": 106.660172,
        "category_user": "D40",
        "severity": "HIGH",
        "description": "Ổ gà sâu trên đường An Dương Vương",
        "image_id": uploaded.json()["image_id"],
    }
    response = client.post(
        "/api/v1/reports",
        json=payload,
        headers=user_auth_header,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == ReportStatus.PENDING_VERIFICATION.value
    assert data["category_user"] == "D40"
    assert data["severity"] == "HIGH"
    assert data["latitude"] == 10.762622
    assert data["longitude"] == 106.660172


def test_get_reports_public_excludes_rejected():
    response = client.get("/api/v1/reports")
    assert response.status_code == 200
    reports = response.json()
    assert isinstance(reports, list)
    for r in reports:
        assert r["status"] != ReportStatus.REJECTED.value


def test_get_my_reports(user_auth_header):
    response = client.get(
        "/api/v1/reports/mine",
        headers=user_auth_header,
    )
    assert response.status_code == 200
    reports = response.json()
    assert isinstance(reports, list)
    for r in reports:
        assert r["user_id"] == 1


def test_get_report_detail():
    # Thử lấy report id=101 (hoặc id đầu tiên vừa tạo)
    response = client.get("/api/v1/reports/101")
    if response.status_code == 200:
        data = response.json()
        assert "id" in data
        assert "category_user" in data
        assert "votes" in data


def test_secure_static_uploads_blocks_invalid_filenames():
    """Bảo mật Static Uploads: Chặn truy cập file lạ hoặc directory traversal, trả 404."""
    # Thử truy cập file không đúng định dạng UUID
    res = client.get("/uploads/arbitrary_file.txt")
    assert res.status_code == 404

    # Thử directory traversal
    res_traversal = client.get("/uploads/../main.py")
    assert res_traversal.status_code in (404, 400)


def test_get_image_api_endpoint_and_security_headers(user_auth_header):
    """Bảo mật Static Uploads: Tải và đọc ảnh qua endpoint an toàn có nosniff và CSP."""
    image_file = io.BytesIO(VALID_PNG_BYTES)
    upload_res = client.post(
        "/api/v1/images",
        files={"file": ("sec_test.png", image_file, "image/png")},
        headers=user_auth_header,
    )
    assert upload_res.status_code == 200
    image_id = upload_res.json()["image_id"]

    # 1. Đọc qua GET /api/v1/images/{image_id}
    api_get_res = client.get(f"/api/v1/images/{image_id}", headers=user_auth_header)
    assert api_get_res.status_code == 200
    assert api_get_res.headers.get("x-content-type-options") == "nosniff"

    # 2. Đọc qua /uploads/{image_id}.png
    static_get_res = client.get(f"/uploads/{image_id}.png")
    assert static_get_res.status_code == 404
    assert client.get(f"/api/v1/images/{image_id}").status_code == 401
    assert api_get_res.headers["cache-control"] == "private, no-store"
    assert "default-src 'none'" in api_get_res.headers.get("content-security-policy", "")


class _KeepOpen:
    """The request-scoped test session, shared with background work and never closed by it."""

    def __init__(self, db):
        self._db = db

    def __getattr__(self, name):
        return getattr(self._db, name)

    def close(self):
        pass


def _server_ai(monkeypatch, predict):
    from app.db.session import get_db
    from app.modules.ai import verification
    from app.modules.ai.service import ai_service

    db = next(app.dependency_overrides[get_db]())
    monkeypatch.setattr(verification, "session_factory", lambda: _KeepOpen(db))
    monkeypatch.setattr(ai_service, "is_model_ready", lambda: True)
    monkeypatch.setattr(ai_service, "predict", predict)


def _report_with_photo(headers, **extra):
    image_id = client.post(
        "/api/v1/images", files={"file": ("road.png", io.BytesIO(VALID_PNG_BYTES), "image/png")}, headers=headers
    ).json()["image_id"]
    body = {"latitude": 10.76, "longitude": 106.66, "category_user": "D40", "image_id": image_id, **extra}
    created = client.post("/api/v1/reports", json=body, headers=headers)
    assert created.status_code == 201
    return created.json()["id"]


def test_server_checks_photo_and_keeps_its_result_apart_from_client_labels(user_auth_header, monkeypatch):
    from app.modules.ai.schemas import AiDetectResponse, DetectionItem

    seen = []

    def predict(data, filename=""):
        seen.append(data[:8])
        return AiDetectResponse(model_version="server-check", inference_time_ms=1.0, detections=[
            DetectionItem(class_code="D20", confidence=0.61, bbox=[0.1, 0.1, 0.5, 0.5])])

    _server_ai(monkeypatch, predict)
    client_label = {"class_code": "D40", "confidence": 0.9, "bbox": [0.2, 0.2, 0.6, 0.6]}
    id_ = _report_with_photo(user_auth_header, ai_detections=[client_label], model_version="SafeRoute-YOLOv12s-v1.1")
    assert seen and seen[0].startswith(b"\x89PNG")  # the stored photo, not client data
    detail = client.get(f"/api/v1/reports/{id_}").json()
    assert detail["ai_detections"] == [client_label]
    assert detail["model_version"] == "SafeRoute-YOLOv12s-v1.1"
    assert detail["server_model_version"] == "server-check"
    assert [d["class_code"] for d in detail["server_detections"]] == ["D20"]
    assert sorted(p["source"] for p in detail["ai_predictions"]) == ["SERVER", "USER_CONFIRMED"]
    assert detail["status"] == "PENDING_VERIFICATION" and detail["severity"] == "MEDIUM"


def test_server_check_failure_or_no_photo_leaves_report_intact(user_auth_header, monkeypatch):
    def broken(data, filename=""):
        raise RuntimeError("synthetic inference failure")

    _server_ai(monkeypatch, broken)
    id_ = _report_with_photo(user_auth_header)
    detail = client.get(f"/api/v1/reports/{id_}").json()
    assert detail["server_detections"] is None and detail["status"] == "PENDING_VERIFICATION"
    plain = client.post(
        "/api/v1/reports", json={"latitude": 10.7, "longitude": 106.6, "category_user": "D00"}, headers=user_auth_header
    ).json()["id"]
    assert client.get(f"/api/v1/reports/{plain}").json()["server_detections"] is None


def test_training_export_takes_only_verified_consented_reports_without_identities(user_auth_header, tmp_path):
    import csv
    from datetime import UTC, datetime, timedelta

    from app.core.config import settings
    from app.db.session import get_db
    from app.models.entities import Report, ReportStatus
    from app.modules.ai.dataset_export import export

    db = next(app.dependency_overrides[get_db]())
    boxed = {"class_code": "D40", "confidence": 0.8, "bbox": [0.2, 0.3, 0.6, 0.7]}
    verified_boxed = _report_with_photo(user_auth_header, ai_detections=[boxed])
    verified_manual = _report_with_photo(user_auth_header)
    _report_with_photo(user_auth_header, ai_detections=[boxed])  # stays pending
    old = _report_with_photo(user_auth_header, ai_detections=[boxed])
    for id_ in (verified_boxed, verified_manual, old):
        db.get(Report, id_).status = ReportStatus.VERIFIED
    since = datetime.now(UTC) - timedelta(minutes=5)
    db.get(Report, old).observed_at = since - timedelta(days=1)  # before the notice covered training
    db.flush()

    summary = export(db, tmp_path / "out", since, upload_dir=settings.UPLOAD_DIR)
    out = tmp_path / "out"
    assert summary["exported_with_boxes"] == 1 and summary["needs_boxes"] == 1
    assert sorted(p.name for p in (out / "images").iterdir()) == [f"report-{verified_boxed}.png"]
    assert sorted(p.name for p in (out / "needs_boxes").iterdir()) == [f"report-{verified_manual}.png"]
    label = (out / "labels" / f"report-{verified_boxed}.txt").read_text().split()
    assert label[0] == "3" and [round(float(v), 3) for v in label[1:]] == [0.4, 0.5, 0.4, 0.4]
    rows = list(csv.DictReader((out / "manifest.csv").open(encoding="utf-8")))
    assert set(rows[0]) == {"report_id", "image", "boxes", "classes", "area"}  # no account data
    rows += csv.DictReader((out / "needs_boxes.csv").open(encoding="utf-8"))
    assert {int(r["report_id"]) for r in rows} == {verified_boxed, verified_manual}  # neither pending nor old
    assert {r["area"] for r in rows} == {"10.76,106.66"}


def _report(headers, **extra):
    body = {"latitude": 10.7, "longitude": 106.6, "category_user": "D40", **extra}
    return client.post("/api/v1/reports", json=body, headers=headers)


def test_filter_accepts_the_same_names_as_a_new_report(user_auth_header):
    made = _report(user_auth_header, category_user="ổ gà").json()
    assert made["category_user"] == "D40"
    for name in ("ổ gà", "Ổ GÀ", "d40"):
        found = client.get("/api/v1/reports", params={"category": name}).json()
        assert made["id"] in [r["id"] for r in found], name


def test_a_report_carries_at_most_one_hundred_ai_boxes(user_auth_header):
    box = {"class_code": "D40", "confidence": 0.9, "bbox": [0.1, 0.1, 0.2, 0.2]}
    assert _report(user_auth_header, ai_detections=[box] * 100).status_code == 201
    assert _report(user_auth_header, ai_detections=[box] * 101).status_code == 422


def test_description_keeps_vietnamese_emoji_and_line_breaks(user_auth_header):
    text = "Ổ gà sâu 😀\nSát lề phải, trước nhà số 5"
    made = _report(user_auth_header, description=text)
    assert made.status_code == 201 and made.json()["description"] == text
