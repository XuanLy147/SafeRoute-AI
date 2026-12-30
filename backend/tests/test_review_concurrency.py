"""Transaction races on a disposable, explicitly opted-in PostGIS database only."""
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, delete, event, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.geo import make_point
from app.models.entities import Report, ReportStatus, ReviewLog, RoleAudit, User, UserRole
from app.modules.admin.router import change_role
from app.modules.admin.schemas import RoleChangeRequest
from app.modules.review.router import review_report_status
from app.modules.review.schemas import ReviewStatusPatchRequest


@pytest.fixture
def committed_fixture():
    url = os.environ.get("SAFEROUTE_TEST_DATABASE_URL", "")
    assert url and (make_url(url).database or "").startswith("saferoute_test_")
    engine = create_engine(url)
    tag = uuid.uuid4().hex
    with Session(engine) as db:
        actor = User(email=f"review-{tag}@example.invalid", password_hash="not-login", role=UserRole.REVIEWER)
        admin = User(email=f"admin-{tag}@example.invalid", password_hash="not-login", role=UserRole.ADMIN)
        db.add_all([actor, admin])
        db.flush()
        # Owned by someone other than the reviewer: nobody decides on their own report.
        report = Report(user_id=admin.id, category_user="D40", severity="LOW",
                        status=ReportStatus.PENDING_VERIFICATION, location=make_point(106.678, 10.755))
        db.add(report)
        db.commit()
        ids = actor.id, admin.id, report.id
    try:
        yield engine, ids
    finally:
        with Session(engine) as db:
            db.execute(delete(ReviewLog).where(ReviewLog.report_id == ids[2]))
            db.execute(delete(RoleAudit).where(RoleAudit.user_id == ids[0]))
            db.execute(delete(Report).where(Report.id == ids[2]))
            db.execute(delete(User).where(User.id.in_(ids[:2])))
            db.commit()
        engine.dispose()


def decide(engine, actor_id, report_id, state=ReportStatus.VERIFIED, barrier=None):
    with Session(engine) as db:
        actor = db.get(User, actor_id)  # Authentication took place before waiting for the report.
        if barrier:
            barrier.wait(timeout=5)
        try:
            review_report_status(report_id, ReviewStatusPatchRequest(status=state, reason="QA concurrency evidence"),
                                 current_user=actor, db=db)
            return 200
        except HTTPException as error:
            db.rollback()
            return error.status_code


def test_demoted_reviewer_cannot_commit_a_decision_waiting_for_report_lock(committed_fixture):
    engine, (actor_id, admin_id, report_id) = committed_fixture
    waiting = threading.Event()
    blocker = Session(engine)
    blocker.scalar(select(Report).where(Report.id == report_id).with_for_update())

    def observe(conn, cursor, statement, parameters, context, executemany):
        if "FROM reports" in statement and "FOR UPDATE" in statement:
            waiting.set()

    event.listen(engine, "before_cursor_execute", observe)
    try:
        with ThreadPoolExecutor(max_workers=1) as workers:
            future = workers.submit(decide, engine, actor_id, report_id)
            try:
                assert waiting.wait(5), "Review did not reach the held report lock"
                with Session(engine) as db:
                    change_role(actor_id, RoleChangeRequest(role=UserRole.USER, expected_role=UserRole.REVIEWER,
                                                          reason="QA revoke while review waits"),
                                actor=db.get(User, admin_id), db=db)
            finally:
                blocker.rollback()
            assert future.result(timeout=10) == 403
        with Session(engine) as db:
            assert db.get(Report, report_id).status == ReportStatus.PENDING_VERIFICATION
            assert db.scalars(select(ReviewLog).where(ReviewLog.report_id == report_id)).all() == []
    finally:
        blocker.close()
        event.remove(engine, "before_cursor_execute", observe)


def test_two_concurrent_decisions_create_exactly_one_audit(committed_fixture):
    engine, (actor_id, admin_id, report_id) = committed_fixture
    barrier = threading.Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as workers:
        a = workers.submit(decide, engine, actor_id, report_id, ReportStatus.VERIFIED, barrier)
        b = workers.submit(decide, engine, admin_id, report_id, ReportStatus.REJECTED, barrier)
        assert sorted([a.result(timeout=10), b.result(timeout=10)]) == [200, 409]
    with Session(engine) as db:
        logs = db.scalars(select(ReviewLog).where(ReviewLog.report_id == report_id)).all()
        assert len(logs) == 1
        assert logs[0].to_status == db.get(Report, report_id).status


def test_same_report_sent_twice_at_once_is_saved_once(committed_fixture):
    from fastapi import BackgroundTasks, Response

    from app.modules.reports.router import create_report
    from app.modules.reports.schemas import ReportCreateRequest

    engine, (_, admin_id, _) = committed_fixture
    request = ReportCreateRequest(client_request_id=uuid.uuid4(), latitude=10, longitude=106, category_user="D40")
    barrier = threading.Barrier(2)

    def send():
        with Session(engine, autoflush=False) as db:
            sender, response = db.get(User, admin_id), Response()
            barrier.wait(timeout=5)
            saved = create_report(request, BackgroundTasks(), response, current_user=sender, db=db)
            return saved.id, response.status_code

    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = [f.result(timeout=10) for f in [workers.submit(send), workers.submit(send)]]
        assert results[0][0] == results[1][0]
    finally:
        with Session(engine) as db:
            db.execute(delete(Report).where(Report.client_request_id == str(request.client_request_id)))
            db.commit()


@pytest.fixture
def submitter(committed_fixture):
    """A user with a password and one pending report, next to the reviewer of committed_fixture."""
    from app.core.security import get_password_hash

    engine, (reviewer_id, _, _) = committed_fixture
    with Session(engine) as db:
        user = User(email=f"sender-{uuid.uuid4().hex}@example.invalid", password_hash=get_password_hash("fixture-password"))
        db.add(user)
        db.flush()
        report = Report(user_id=user.id, category_user="D40", severity="LOW",
                        status=ReportStatus.PENDING_VERIFICATION, location=make_point(106.678, 10.755))
        db.add(report)
        db.commit()
        ids = user.id, report.id
    try:
        yield engine, reviewer_id, *ids
    finally:
        with Session(engine) as db:
            db.execute(delete(ReviewLog).where(ReviewLog.report_id == ids[1]))
            db.execute(delete(Report).where(Report.user_id == ids[0]))
            db.execute(delete(User).where(User.id == ids[0]))
            db.commit()


def wait_until_blocked(engine):
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as probe:
        for _ in range(100):
            if probe.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE cardinality(pg_blocking_pids(pid)) > 0")):
                return
            time.sleep(0.05)
    raise AssertionError("Nothing is waiting for a lock")


def test_deleting_an_account_during_a_review_does_not_deadlock(submitter):
    from app.modules.auth.account import delete_account

    engine, reviewer_id, user_id, report_id = submitter

    def leave():
        with Session(engine, autoflush=False) as db:
            delete_account(db, db.get(User, user_id), "fixture-password")

    with ThreadPoolExecutor(max_workers=1) as worker, Session(engine) as db:
        db.query(Report).filter(Report.id == report_id).with_for_update().one()  # The review has the report.
        leaving = worker.submit(leave)
        wait_until_blocked(engine)
        review_report_status(report_id, ReviewStatusPatchRequest(status=ReportStatus.VERIFIED, reason="QA lock order"),
                             current_user=db.get(User, reviewer_id), db=db)
        leaving.result(timeout=10)
    with Session(engine) as db:
        assert db.get(User, user_id).deleted_at is not None
        assert db.get(Report, report_id).status == ReportStatus.VERIFIED


def test_nothing_is_added_for_an_account_being_deleted(submitter):
    from fastapi import BackgroundTasks, Response

    from app.modules.reports.router import create_report
    from app.modules.reports.schemas import ReportCreateRequest

    engine, _, user_id, _ = submitter
    signed_in = threading.Event()

    def send():
        with Session(engine, autoflush=False) as db:
            sender = db.get(User, user_id)
            signed_in.set()
            with pytest.raises(HTTPException) as refused:
                create_report(ReportCreateRequest(latitude=10, longitude=106, category_user="D40"),
                              BackgroundTasks(), Response(), current_user=sender, db=db)
            return refused.value.status_code

    with ThreadPoolExecutor(max_workers=1) as worker, Session(engine) as db:
        user = db.query(User).filter(User.id == user_id).with_for_update().one()
        sending = worker.submit(send)
        assert signed_in.wait(5)
        wait_until_blocked(engine)
        user.deleted_at = datetime.now(UTC)
        db.commit()
        assert sending.result(timeout=10) == 401
