"""Every background job the worker knows (REL-005). Owner: Person 1 (shared — add your job here).

Kinds are "<area>.<what>". PERIODIC lists the jobs the worker queues on its own, and how often.
"""

from datetime import timedelta

from sqlalchemy import delete

import app.core.mailer  # noqa: F401  ("email.send")
from app.core import clock
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.jobs import Job, handler
from app.modules.ai_quality.models import NLQuery

PERIODIC: dict[str, timedelta] = {
    "bookings.expire": timedelta(minutes=15),
    "cleanup.daily": timedelta(days=1),
}


@handler("bookings.expire")
def expire_bookings(payload: dict) -> None:
    """BL-002: overdue requests and unpaid bookings expire and both sides are told, even when nobody is on the site."""
    from app.modules.bookings.expiry import expire_overdue, send_expiry_emails

    with SessionLocal() as db:
        ids = expire_overdue(db)
    if ids:
        send_expiry_emails(ids)


@handler("cleanup.daily")
def cleanup(payload: dict) -> None:
    """Keeps tables from growing forever and applies the data retention periods (PRIV-004, app/core/retention.py):
    finished jobs after JOB_RETENTION_DAYS, hotel-search questions after NL_QUERY_RETENTION_DAYS, then chats, scans,
    old bookings and payments, the audit trail, unconfirmed accounts and ended sessions. Failed jobs stay."""
    from app.core.retention import apply_retention

    now = clock.now()
    with SessionLocal() as db:
        db.execute(
            delete(Job).where(Job.status == "done", Job.finished_at < now - timedelta(settings.job_retention_days))
        )
        db.execute(delete(NLQuery).where(NLQuery.created_at < now - timedelta(settings.nl_query_retention_days)))
        db.commit()
        apply_retention(db)
