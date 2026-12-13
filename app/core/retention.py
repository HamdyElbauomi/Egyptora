"""How long each kind of data is kept (PRIV-004). Owner: Person 1 (shared).

Owner decision (2026-12-13), also stated in the privacy policy:
- messages to the trip assistant (and the changes they proposed): 1 year
- scan photos: 1 year, unless the traveler allowed them for training (PRIV-005)
- hotel-search questions: 90 days (with the daily job since REL-005)
- bookings and payments: 5 years after the stay, for accounting
- records of staff actions (audit trail): 2 years
- accounts whose email was never confirmed (travelers): 30 days
- ended sign-in sessions: 30 days after they expired
Every period is a setting (RETENTION_*). The daily clean-up job (app/jobs.py) calls apply_retention().
"""

import logging
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import AuditEvent
from app.core.config import settings
from app.modules.accounts.models import User, UserSession
from app.modules.bookings.models import Booking
from app.modules.chat.models import ChatMessage
from app.modules.payments.models import Payment
from app.modules.places.models import Scan

log = logging.getLogger("egyptora.retention")


def apply_retention(db: Session) -> dict[str, int]:
    """Deletes what is past its period. Returns how many rows of each kind went. Commits."""
    from app.modules.accounts.privacy import delete_account, delete_files

    now = clock.now()
    days = lambda n: now - timedelta(days=n)  # noqa: E731
    gone: dict[str, int] = {}

    # chats: their proposed changes go with them (ON DELETE CASCADE)
    gone["chat_messages"] = db.execute(
        delete(ChatMessage).where(ChatMessage.created_at < days(settings.retention_chat_days))
    ).rowcount

    old_scans = list(
        db.execute(
            select(Scan.id, Scan.image_url).where(
                Scan.created_at < days(settings.retention_scan_days), Scan.training_ok.is_(False)
            )
        )
    )
    if old_scans:
        db.execute(delete(Scan).where(Scan.id.in_([s.id for s in old_scans])))
    gone["scans"] = len(old_scans)

    # bookings whose stay ended more than the period ago, with their payments
    cutoff = clock.today() - timedelta(days=settings.retention_booking_days)
    old_bookings = [
        b.id
        for b in db.scalars(select(Booking).where(Booking.check_in < cutoff))
        if b.check_in + timedelta(days=b.nights) < cutoff
    ]
    if old_bookings:
        gone["payments"] = db.execute(delete(Payment).where(Payment.booking_id.in_(old_bookings))).rowcount
        db.execute(delete(Booking).where(Booking.id.in_(old_bookings)))
    gone["bookings"] = len(old_bookings)

    gone["audit_events"] = db.execute(
        delete(AuditEvent).where(AuditEvent.created_at < days(settings.retention_audit_days))
    ).rowcount
    gone["sessions"] = db.execute(
        delete(UserSession).where(UserSession.expires_at < days(settings.retention_session_days))
    ).rowcount
    db.commit()

    files = [s.image_url for s in old_scans]
    unconfirmed = db.scalars(
        select(User).where(
            User.role == "traveler",
            User.email_verified_at.is_(None),
            User.created_at < days(settings.retention_unconfirmed_account_days),
        )
    ).all()
    for user in unconfirmed:  # the same deletion a traveler can ask for (PRIV-002)
        try:
            _, more = delete_account(db, user)
            db.commit()
            files += more
        except Exception:  # e.g. a paid stay ahead can't happen without a confirmed email; skip, try tomorrow
            db.rollback()
            log.exception("could not delete an unconfirmed account", extra={"user_id": user.id})
    gone["unconfirmed_accounts"] = len(unconfirmed)
    delete_files(files)
    log.info("retention applied", extra={"event": "retention", **gone})
    return gone
