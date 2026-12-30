"""How long a report counts. Roads get repaired; old evidence must not stay on the map forever.

A verified hazard stays for 180 days after it was last seen (reported, or confirmed by
another user). A report nobody reviewed leaves after 30 days. Expired reports are kept
for their submitter and for reviewers, they only leave the public map and the scoring.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, or_

from app.models.entities import Report, ReportStatus

VERIFIED_DAYS = 180
PENDING_DAYS = 30


def last_seen_column():
    return func.coalesce(Report.last_confirmed_at, Report.observed_at)


def active_filter(now: datetime | None = None):
    now = now or datetime.now(UTC)
    return or_(
        and_(Report.status == ReportStatus.VERIFIED, last_seen_column() >= now - timedelta(days=VERIFIED_DAYS)),
        and_(
            Report.status == ReportStatus.PENDING_VERIFICATION,
            last_seen_column() >= now - timedelta(days=PENDING_DAYS),
        ),
    )


def is_expired(report: Report, now: datetime | None = None) -> bool:
    days = {ReportStatus.VERIFIED: VERIFIED_DAYS, ReportStatus.PENDING_VERIFICATION: PENDING_DAYS}.get(report.status)
    if days is None:
        return False
    return (report.last_confirmed_at or report.observed_at) < (now or datetime.now(UTC)) - timedelta(days=days)
