"""Report life cycle, notifications, idempotent sending and account state, on real PostGIS."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.entities import CommunityVote, Report, ReportImage, ReportStatus, User, UserRole
from app.modules.routing.hazards import attach_route_hazards
from app.modules.routing.polyline import encode_polyline
from app.modules.routing.schemas import EvaluatedRoute
from tests.test_tv345_integration import account, http, png  # noqa: F401

API = "/api/v1"


def staff(http, db, role=UserRole.REVIEWER, email="staff@example.com"):  # noqa: F811
    data, headers = account(http, email)
    db.get(User, data["user_id"]).role = role
    db.commit()
    return headers


def send(http, headers, **extra):  # noqa: F811
    body = {"latitude": 10.005, "longitude": 106, "category_user": "D40", "severity": "HIGH", **extra}
    return http.post(f"{API}/reports", headers=headers, json=body)


def decide(http, headers, id_, status):  # noqa: F811
    return http.patch(f"{API}/reports/{id_}/status", headers=headers, json={"status": status, "reason": "Đã kiểm tra"})


def public_ids(http, query=""):  # noqa: F811
    return [r["id"] for r in http.get(f"{API}/reports{query}").json()]


def age(db, id_, days, confirmed=None):
    report = db.get(Report, id_)
    report.observed_at = datetime.now(UTC) - timedelta(days=days)
    report.last_confirmed_at = None if confirmed is None else datetime.now(UTC) - timedelta(days=confirmed)
    db.commit()


def near_route(db):
    route = EvaluatedRoute(id="r", summary="", distance_meters=1000, duration_seconds=60,
                           polyline=encode_polyline([(10.0, 106.0), (10.01, 106.0)]))
    attach_route_hazards([route], db)
    return [int(h.id) for h in route.nearby_hazards]


# ---- place

def test_every_reader_gets_the_place_that_was_sent(http, db):  # noqa: F811
    _, sender = account(http)
    admin = staff(http, db, UserRole.ADMIN)
    id_ = send(http, sender, latitude=10.7554, longitude=106.6782).json()["id"]
    answers = {
        "public": http.get(f"{API}/reports").json()[0],
        "mine": http.get(f"{API}/reports/mine", headers=sender).json()[0],
        "detail": http.get(f"{API}/reports/{id_}", headers=sender).json(),
        "queue": http.get(f"{API}/admin/reports", headers=admin).json()[0],
    }
    assert {name: (r["id"], r["latitude"], r["longitude"]) for name, r in answers.items()} == dict.fromkeys(
        answers, (id_, 10.7554, 106.6782)
    )


# ---- categories

@pytest.mark.parametrize("value,stored", [("D40", "D40"), ("ổ gà", "D40"), (" nứt đường ", "Nứt đường"), ("repair", "Repair")])
def test_known_categories_are_stored_in_one_spelling(http, value, stored):  # noqa: F811
    _, user = account(http)
    assert send(http, user, category_user=value).json()["category_user"] == stored


def test_unknown_category_is_refused(http, db):  # noqa: F811
    _, user = account(http)
    assert send(http, user, category_user="abc").status_code == 422
    assert db.scalar(select(func.count()).select_from(Report)) == 0


# ---- resolve and expiry

def test_resolved_leaves_map_and_scoring_but_stays_readable(http, db):  # noqa: F811
    _, user = account(http)
    review = staff(http, db)
    id_ = send(http, user).json()["id"]
    assert decide(http, review, id_, "RESOLVED").status_code == 409  # not verified yet
    assert decide(http, review, id_, "VERIFIED").status_code == 200
    assert public_ids(http) == [id_] == near_route(db)
    assert decide(http, review, id_, "REJECTED").status_code == 409
    assert decide(http, review, id_, "RESOLVED").status_code == 200
    assert public_ids(http) == [] == near_route(db)
    assert public_ids(http, "?status=RESOLVED") == [id_]
    assert http.get(f"{API}/reports/{id_}").json()["status"] == "RESOLVED"
    assert decide(http, review, id_, "VERIFIED").status_code == 409


def test_only_reviewers_resolve_and_never_their_own(http, db):  # noqa: F811
    _, user = account(http)
    review, other = staff(http, db), staff(http, db, email="other-staff@example.com")
    id_ = send(http, review).json()["id"]
    assert decide(http, other, id_, "VERIFIED").status_code == 200
    assert decide(http, user, id_, "RESOLVED").status_code == 403
    assert decide(http, review, id_, "RESOLVED").status_code == 403


@pytest.mark.parametrize("status,fresh,stale", [("PENDING_VERIFICATION", 29, 31), ("VERIFIED", 179, 181)])
def test_old_reports_leave_map_and_scoring_for_everyone_but_their_sender(http, db, status, fresh, stale):  # noqa: F811
    _, user = account(http)
    id_ = send(http, user).json()["id"]
    db.get(Report, id_).status = ReportStatus(status)
    age(db, id_, fresh)
    assert public_ids(http) == [id_] == near_route(db)
    age(db, id_, stale)
    assert public_ids(http) == [] == near_route(db)
    assert public_ids(http, f"?status={status}") == []
    mine = http.get(f"{API}/reports/mine", headers=user).json()
    assert mine[0]["is_expired"] is True


def test_confirmation_keeps_an_old_hazard(http, db):  # noqa: F811
    _, user = account(http)
    _, neighbour = account(http, "neighbour@example.com")
    review = staff(http, db)
    id_ = send(http, user).json()["id"]
    url = f"{API}/reports/{id_}/condition"
    assert http.put(url, headers=neighbour, json={"state": "STILL_THERE"}).status_code == 409  # pending
    decide(http, review, id_, "VERIFIED")
    age(db, id_, 170)
    assert http.put(url, headers=user, json={"state": "STILL_THERE"}).status_code == 403
    assert http.put(url, json={"state": "STILL_THERE"}).status_code == 401
    answer = http.put(url, headers=neighbour, json={"state": "STILL_THERE"})
    assert answer.status_code == 200 and answer.json()["still_there_count"] == 1
    db.get(Report, id_).observed_at = datetime.now(UTC) - timedelta(days=300)
    db.commit()
    assert public_ids(http) == [id_] == near_route(db)


def test_fixed_claims_inform_reviewers_without_deciding(http, db):  # noqa: F811
    _, user = account(http)
    _, neighbour = account(http, "neighbour@example.com")
    review = staff(http, db)
    id_ = send(http, user).json()["id"]
    decide(http, review, id_, "VERIFIED")
    url = f"{API}/reports/{id_}/condition"
    http.put(url, headers=neighbour, json={"state": "STILL_THERE"})
    changed = http.put(url, headers=neighbour, json={"state": "FIXED"}).json()
    assert (changed["state"], changed["fixed_count"], changed["still_there_count"]) == ("FIXED", 1, 0)
    assert http.put(url, headers=user, json={"state": "FIXED"}).json()["fixed_count"] == 2  # sender may say so
    assert public_ids(http) == [id_]  # still official
    assert [r["id"] for r in http.get(f"{API}/review/fixed-claims", headers=review).json()] == [id_]
    assert http.get(f"{API}/review/fixed-claims", headers=user).status_code == 403
    decide(http, review, id_, "RESOLVED")
    assert http.get(f"{API}/review/fixed-claims", headers=review).json() == []


# ---- sending twice

def test_same_request_id_returns_the_same_report(http, db):  # noqa: F811
    _, user = account(http)
    _, other = account(http, "other@example.com")
    key = str(uuid4())
    first = send(http, user, client_request_id=key)
    again = send(http, user, client_request_id=key)
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["id"] == again.json()["id"]
    assert send(http, other, client_request_id=key).json()["id"] != first.json()["id"]
    assert db.scalar(select(func.count()).select_from(Report)) == 2


def test_late_report_keeps_its_time_within_seven_days(http):  # noqa: F811
    _, user = account(http)
    seen = datetime.now(UTC) - timedelta(days=2)
    saved = send(http, user, observed_at=seen.isoformat()).json()
    assert datetime.fromisoformat(saved["observed_at"]) == seen
    old = datetime.now(UTC) - timedelta(days=8)
    assert send(http, user, observed_at=old.isoformat()).status_code == 422
    # A phone clock that runs fast: accepted, but never stored in the future.
    ahead = send(http, user, observed_at=(datetime.now(UTC) + timedelta(hours=1)).isoformat())
    assert ahead.status_code == 201
    assert datetime.fromisoformat(ahead.json()["observed_at"]) <= datetime.now(UTC)
    assert send(http, user, observed_at="2026-12-29T08:00:00").status_code == 422  # no time zone


def test_taking_back_a_confirmation_ends_its_effect(http, db):  # noqa: F811
    _, user = account(http)
    _, other = account(http, "other@example.com")
    id_ = send(http, user).json()["id"]
    decide(http, staff(http, db), id_, "VERIFIED")
    age(db, id_, 200)
    url = f"{API}/reports/{id_}/condition"
    http.put(url, headers=other, json={"state": "STILL_THERE"})
    assert id_ in public_ids(http)
    assert http.put(url, headers=other, json={"state": "FIXED"}).json()["last_confirmed_at"] is None
    assert id_ not in public_ids(http)


def test_public_list_puts_recently_confirmed_first(http, db):  # noqa: F811
    _, user = account(http)
    review = staff(http, db)
    old, new = send(http, user).json()["id"], send(http, user).json()["id"]
    for id_ in (old, new):
        decide(http, review, id_, "VERIFIED")
    age(db, old, 170, confirmed=0)
    age(db, new, 5)
    assert public_ids(http, "?limit=1") == [old]


# ---- notifications

def test_decisions_notify_only_the_sender(http, db):  # noqa: F811
    _, user = account(http)
    _, other = account(http, "other@example.com")
    review = staff(http, db)
    id_ = send(http, user).json()["id"]
    decide(http, review, id_, "VERIFIED")
    decide(http, review, id_, "RESOLVED")
    inbox = http.get(f"{API}/notifications", headers=user).json()
    assert inbox["unread"] == 2
    assert [(n["kind"], n["report_id"], n["category_user"]) for n in inbox["items"]] == [
        ("RESOLVED", id_, "D40"), ("VERIFIED", id_, "D40")]
    assert http.get(f"{API}/notifications", headers=other).json() == {"unread": 0, "items": []}
    newest = inbox["items"][0]["id"]
    assert http.post(f"{API}/notifications/read?up_to={newest}", headers=other).json()["unread"] == 0
    assert http.get(f"{API}/notifications", headers=user).json()["unread"] == 2
    assert http.post(f"{API}/notifications/read?up_to={newest - 1}", headers=user).json()["unread"] == 1
    assert http.post(f"{API}/notifications/read?up_to={newest}", headers=user).json()["unread"] == 0
    assert http.get(f"{API}/notifications").status_code == 401


# ---- account

def test_password_change_ends_other_sessions(http):  # noqa: F811
    _, old = account(http)
    url, new = f"{API}/auth/change-password", "another-password"
    assert http.post(url, headers=old, json={"current_password": "wrong-one", "new_password": new}).status_code == 403
    same = {"current_password": "fixture-password", "new_password": "fixture-password"}
    assert http.post(url, headers=old, json=same).status_code == 400
    changed = http.post(url, headers=old, json={"current_password": "fixture-password", "new_password": new})
    assert changed.status_code == 200
    assert http.get(f"{API}/auth/me", headers=old).status_code == 401
    fresh = {"Authorization": "Bearer " + changed.json()["access_token"]}
    assert http.get(f"{API}/auth/me", headers=fresh).status_code == 200
    login = lambda p: http.post(f"{API}/auth/login", json={"email": "integration@example.com", "password": p})  # noqa: E731
    assert (login("fixture-password").status_code, login(new).status_code) == (401, 200)


def test_reset_code_works_once_and_expires(http, db):  # noqa: F811
    data, user = account(http)
    boss = staff(http, db, UserRole.ADMIN, "boss@example.com")
    issue = f"{API}/admin/users/{data['user_id']}/reset-code"
    assert http.post(issue, headers=user).status_code == 403
    code = http.post(issue, headers=boss).json()["code"]
    assert db.get(User, data["user_id"]).reset_code_hash not in (None, code)

    def reset(value, email="integration@example.com"):
        body = {"email": email, "code": value, "new_password": "brand-new-password"}
        return http.post(f"{API}/auth/reset-password", json=body)

    wrong, unknown = reset("AAAAA-AAAAA"), reset(code, "nobody@example.com")
    assert (wrong.status_code, wrong.json()) == (unknown.status_code, unknown.json()) == (400, wrong.json())
    assert reset(code.lower().replace("-", " ")).status_code == 200  # typed by hand
    assert reset(code).status_code == 400
    assert http.get(f"{API}/auth/me", headers=user).status_code == 401
    code = http.post(issue, headers=boss).json()["code"]
    db.get(User, data["user_id"]).reset_code_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert reset(code).status_code == 400


def test_deleting_an_account_removes_the_person_and_keeps_verified_hazards(http, db):  # noqa: F811
    data, user = account(http)
    _, other = account(http, "other@example.com")
    review = staff(http, db)

    def with_photo():
        image = http.post(f"{API}/images", headers=user, files={"file": ("a.png", png(), "image/png")}).json()
        return image["image_id"]

    kept = send(http, user, image_id=with_photo(), description="Trước nhà tôi").json()["id"]
    gone = send(http, user, image_id=with_photo()).json()["id"]
    with_photo()  # uploaded, never sent
    decide(http, review, kept, "VERIFIED")
    theirs = send(http, other).json()["id"]
    http.post(f"{API}/reports/{theirs}/votes", headers=user, json={"vote_type": "SUPPORT"})
    rejected = send(http, user, image_id=with_photo(), description="Biển số 59X").json()["id"]
    decide(http, review, rejected, "REJECTED")
    # A photo stored before keys carried the extension.
    legacy = db.scalar(select(ReportImage).where(ReportImage.report_id == gone))
    legacy.object_key = legacy.object_key.split(".")[0]
    db.commit()
    assert len(list(Path(settings.UPLOAD_DIR).iterdir())) == 4

    url = f"{API}/auth/delete-account"
    assert http.post(url, headers=user, json={"password": "wrong"}).status_code == 403
    assert http.post(url, headers=user, json={"password": "fixture-password"}).json() == {"deleted": True}
    db.expire_all()
    refused = db.get(Report, rejected)
    assert (refused.description, refused.images, len(refused.review_logs)) == (None, [], 1)
    row = db.get(User, data["user_id"])
    assert (row.full_name, row.password_hash, row.email) == (None, "!", f"deleted-{row.id}@deleted.invalid")
    assert db.get(Report, gone) is None and db.get(Report, kept).description is None
    assert db.scalar(select(func.count()).select_from(CommunityVote)) == 0
    assert db.scalar(select(func.count()).select_from(ReportImage)) == 1
    assert len(list(Path(settings.UPLOAD_DIR).iterdir())) == 1
    assert kept in public_ids(http)
    assert http.get(f"{API}/auth/me", headers=user).status_code == 401
    login = {"email": "integration@example.com", "password": "fixture-password"}
    assert http.post(f"{API}/auth/login", json=login).status_code == 401
    account(http)  # the address is free again


def test_voters_see_photos_of_public_reports_only(http, db):  # noqa: F811
    _, user = account(http)
    _, voter = account(http, "voter@example.com")
    review = staff(http, db)

    def upload():
        return http.post(f"{API}/images", headers=user, files={"file": ("a.png", png(), "image/png")}).json()

    def seen_by(headers, photo):
        return http.get(photo["url"], headers=headers).status_code

    photo = upload()
    assert seen_by(voter, photo) == 403  # not part of a report yet
    id_ = send(http, user, image_id=photo["image_id"]).json()["id"]
    assert (seen_by(voter, photo), http.get(photo["url"]).status_code) == (200, 401)
    decide(http, review, id_, "REJECTED")
    assert (seen_by(voter, photo), seen_by(user, photo), seen_by(review, photo)) == (403, 200, 200)


def test_last_admin_cannot_leave(http, db):  # noqa: F811
    boss = staff(http, db, UserRole.ADMIN, "boss@example.com")
    url, body = f"{API}/auth/delete-account", {"password": "fixture-password"}
    assert http.post(url, headers=boss, json=body).status_code == 409
    staff(http, db, UserRole.ADMIN, "second-boss@example.com")
    assert http.post(url, headers=boss, json=body).status_code == 200
