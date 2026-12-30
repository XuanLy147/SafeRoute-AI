import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.models.entities import ReportStatus, UserRole

client = TestClient(app)


@pytest.fixture
def user_header():
    token = create_access_token(data={"sub": "1", "role": UserRole.USER.value, "email": "user@saferoute.ai"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def reviewer_header():
    token = create_access_token(data={"sub": "2", "role": UserRole.REVIEWER.value, "email": "reviewer@saferoute.ai"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def created_report_id(user_header):
    res = client.post(
        "/api/v1/reports",
        json={
            "latitude": 10.762622,
            "longitude": 106.660172,
            "category_user": "D40",
            "severity": "HIGH",
            "description": "Test report for voting and review",
        },
        headers=user_header,
    )
    return res.json()["id"]


@pytest.fixture
def other_user_header():
    token = create_access_token(data={"sub": "99", "role": UserRole.USER.value, "email": "tv2_user@saferoute.ai"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_header():
    token = create_access_token(data={"sub": "3", "role": UserRole.ADMIN.value, "email": "admin@saferoute.ai"})
    return {"Authorization": f"Bearer {token}"}


def test_community_vote_and_duplicate_prevention(other_user_header, created_report_id):
    """
    Quy tắc nghiệp vụ:
    1. Vote SUPPORT/OPPOSE/UNSURE.
    2. Một user chỉ được vote 1 lần / report -> lần 2 trả 409 Conflict.
    3. Vote KHÔNG làm thay đổi status của report sang VERIFIED.
    """
    report_id = created_report_id

    # Vote lần 1 -> Thành công 201 Created
    vote_res = client.post(
        f"/api/v1/reports/{report_id}/votes",
        json={"vote": "SUPPORT", "note": "Hôm qua đi qua suýt ngã"},
        headers=other_user_header,
    )
    assert vote_res.status_code == 201
    assert vote_res.json()["vote"] == "SUPPORT"

    # Vote lần 2 cùng user trên cùng report -> 409 Conflict
    dup_res = client.post(
        f"/api/v1/reports/{report_id}/votes",
        json={"vote": "SUPPORT"},
        headers=other_user_header,
    )
    assert dup_res.status_code == 409
    assert "Không thể vote nhiều lần" in dup_res.json()["detail"]

    # Kiểm tra trạng thái report vẫn là PENDING_VERIFICATION (Vote không tự duyệt)
    detail_res = client.get(f"/api/v1/reports/{report_id}")
    if detail_res.status_code == 200:
        assert detail_res.json()["status"] == ReportStatus.PENDING_VERIFICATION.value


def test_vote_with_tv2_vote_type_contract(created_report_id):
    """
    Nhiệm vụ 2: Kiểm tra tương thích contract TV2 Android (trường vote_type).
    """
    token = create_access_token(data={"sub": "99", "role": UserRole.USER.value, "email": "tv2_user@saferoute.ai"})
    vote_res = client.post(
        f"/api/v1/reports/{created_report_id}/votes",
        json={"vote_type": "SUPPORT", "note": "Gửi từ Android Retrofit của TV2"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert vote_res.status_code == 201
    assert vote_res.json()["vote"] == "SUPPORT"
    assert vote_res.json()["vote_type"] == "SUPPORT"


def test_user_cannot_verify_report_returns_403(user_header, created_report_id):
    """
    USER bypass gọi endpoint phê duyệt -> BẮT BUỘC 403 Forbidden.
    """
    res = client.patch(
        f"/api/v1/reports/{created_report_id}/status",
        json={"status": "VERIFIED", "reason": "Tự duyệt báo cáo của mình"},
        headers=user_header,
    )
    assert res.status_code == 403
    assert "Truy cập bị từ chối" in res.json()["detail"]


def test_reviewer_must_provide_reason(reviewer_header, created_report_id):
    """
    Reviewer duyệt hoặc từ chối mà thiếu reason -> Bị chặn với mã 422 Unprocessable Entity.
    """
    res = client.patch(
        f"/api/v1/reports/{created_report_id}/status",
        json={"status": "VERIFIED", "reason": "   "},
        headers=reviewer_header,
    )
    assert res.status_code == 422
    data = res.json()
    detail_str = str(data.get("detail", ""))
    assert "reason" in detail_str or "String should have at least 5 characters" in detail_str


def test_reviewer_verifies_report_with_audit_log(reviewer_header, created_report_id):
    """
    Reviewer duyệt báo cáo với lý do hợp lệ -> Cập nhật VERIFIED và ghi audit log.
    """
    res = client.patch(
        f"/api/v1/reports/{created_report_id}/status",
        json={"status": "VERIFIED", "reason": "Ảnh rõ ổ gà sâu nguy hiểm, đúng vị trí"},
        headers=reviewer_header,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "VERIFIED"
    assert data["actor_id"] == 2
    assert "Ảnh rõ ổ gà sâu" in data["reason"]

    # Kiểm tra report detail đã chuyển sang VERIFIED
    detail = client.get(f"/api/v1/reports/{created_report_id}").json()
    assert detail["status"] == "VERIFIED"


def _review(report_id, header, status="VERIFIED"):
    return client.patch(
        f"/api/v1/reports/{report_id}/status", json={"status": status, "reason": "Đã kiểm tra ảnh và vị trí"}, headers=header
    )


def test_submitter_cannot_vote_on_own_report(user_header, created_report_id):
    res = client.post(f"/api/v1/reports/{created_report_id}/votes", json={"vote": "SUPPORT"}, headers=user_header)
    assert res.status_code == 403
    assert client.get(f"/api/v1/reports/{created_report_id}").json()["votes"]["total"] == 0


def test_decided_report_takes_no_more_votes(reviewer_header, other_user_header, created_report_id):
    assert _review(created_report_id, reviewer_header).status_code == 200
    res = client.post(f"/api/v1/reports/{created_report_id}/votes", json={"vote": "OPPOSE"}, headers=other_user_header)
    assert res.status_code == 409


def test_reviewer_cannot_review_own_report(reviewer_header, admin_header):
    own = client.post(
        "/api/v1/reports",
        json={"latitude": 10.76, "longitude": 106.66, "category_user": "D00", "severity": "LOW"},
        headers=reviewer_header,
    ).json()["id"]
    res = _review(own, reviewer_header)
    assert res.status_code == 403
    assert client.get(f"/api/v1/reports/{own}").json()["status"] == "PENDING_VERIFICATION"
    assert _review(own, admin_header).status_code == 200


def test_public_views_do_not_reveal_submitter_or_reviewer(
    user_header, reviewer_header, other_user_header, created_report_id
):
    assert _review(created_report_id, reviewer_header).status_code == 200
    public = client.get(f"/api/v1/reports/{created_report_id}").json()
    assert public["user_id"] is None and public["is_mine"] is False
    assert public["audit_logs"][0]["reviewer_id"] is None
    assert public["review_logs"][0]["actor_id"] is None
    assert public["audit_logs"][0]["reason"]  # the decision and its reason stay public
    listed = [r for r in client.get("/api/v1/reports").json() if r["id"] == created_report_id]
    assert listed and listed[0]["user_id"] is None

    other = client.get(f"/api/v1/reports/{created_report_id}", headers=other_user_header).json()
    assert other["user_id"] is None and other["is_mine"] is False
    owner = client.get(f"/api/v1/reports/{created_report_id}", headers=user_header).json()
    assert owner["user_id"] == 1 and owner["is_mine"] is True
    staff = client.get(f"/api/v1/reports/{created_report_id}", headers=reviewer_header).json()
    assert staff["user_id"] == 1 and staff["audit_logs"][0]["reviewer_id"] == "2"


def test_rejected_report_is_visible_only_to_submitter_and_reviewers(
    user_header, reviewer_header, other_user_header, created_report_id
):
    assert _review(created_report_id, reviewer_header, "REJECTED").status_code == 200
    url = f"/api/v1/reports/{created_report_id}"
    assert client.get(url).status_code == 404
    assert client.get(url, headers=other_user_header).status_code == 404
    assert client.get(url, headers={"Authorization": "Bearer expired.or.bad"}).status_code == 404
    assert client.get(url, headers=user_header).json()["status"] == "REJECTED"
    assert client.get(url, headers=reviewer_header).status_code == 200


def test_my_reports_and_queue_paginate(user_header, reviewer_header):
    ids = [
        client.post(
            "/api/v1/reports",
            json={"latitude": 10.7 + i / 1000, "longitude": 106.6, "category_user": "D10", "severity": "LOW"},
            headers=user_header,
        ).json()["id"]
        for i in range(3)
    ]
    page = client.get("/api/v1/reports/mine?limit=2", headers=user_header).json()
    rest = client.get("/api/v1/reports/mine?limit=2&offset=2", headers=user_header).json()
    assert len(page) == 2 and all(r["is_mine"] for r in page)
    assert {r["id"] for r in page + rest} >= set(ids)
    assert client.get("/api/v1/reports/mine?limit=501", headers=user_header).status_code == 422
    queue = client.get("/api/v1/review/queue?limit=1", headers=reviewer_header).json()
    assert len(queue) == 1


def test_vote_without_an_answer_is_not_counted_as_support(other_user_header, created_report_id):
    url = f"/api/v1/reports/{created_report_id}/votes"
    assert client.post(url, json={}, headers=other_user_header).status_code == 422
    assert client.post(url, json={"note": "?"}, headers=other_user_header).status_code == 422
    assert client.get(url + "/mine", headers=other_user_header).json() == {"vote": None}


def test_my_vote_does_not_reveal_a_rejected_report(user_header, reviewer_header, other_user_header, created_report_id):
    _review(created_report_id, reviewer_header, "REJECTED")
    url = f"/api/v1/reports/{created_report_id}/votes/mine"
    assert client.get(url, headers=other_user_header).status_code == 404
    assert client.get(url, headers=user_header).status_code == 200
    assert client.get(url, headers=reviewer_header).status_code == 200
