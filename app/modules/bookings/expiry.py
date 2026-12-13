"""Bookings that run out of time (BL-002). Owner: Person 6.

Owner decision (2026-12-12): the company has 24 hours to answer a request, and the traveler has 24 hours to pay
once it is confirmed. A booking can't be paid after its check-in day either. A request or an unpaid booking
past its deadline becomes "expired": the room is free again and both sides get an email.

Expiry happens in two ways:
- every request that shows or changes bookings first runs expire_overdue() (one UPDATE on the status index), and
  confirm and pay check the deadline of their own booking again after locking it, so a missed sweep can't let a
  late answer or payment through;
- the job worker (python -m scripts.worker, REL-005) runs the same sweep every 15 minutes ("bookings.expire"), so
  the emails go out on time even when nobody is using the site. `python -m scripts.expire_bookings` runs it once.
"""

from datetime import datetime, time, timedelta

from fastapi import BackgroundTasks, Depends
from sqlalchemy import and_, case, or_, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.database import get_db
from app.modules.bookings.models import Booking

ANSWER_WITHIN = timedelta(hours=24)  # pending → the company confirms or rejects
PAY_WITHIN = timedelta(hours=24)  # confirmed → the traveler pays
NO_ANSWER = "The company didn't answer within 24 hours"
NOT_PAID = "Not paid within 24 hours of the confirmation"
STAY_PASSED = "The check-in day has passed"


def end_of_check_in_day(booking: Booking) -> datetime:
    """Midnight after the check-in day, Cairo time: paying is possible up to then."""
    return datetime.combine(booking.check_in + timedelta(days=1), time(), tzinfo=clock.BUSINESS_TZ)


def deadline(booking: Booking) -> datetime | None:
    """When a pending or confirmed booking expires; None for the others."""
    if booking.status == "pending":
        due = booking.created_at + ANSWER_WITHIN
    elif booking.status == "confirmed" and booking.confirmed_at is not None:
        due = booking.confirmed_at + PAY_WITHIN
    else:
        return None
    return min(due, end_of_check_in_day(booking))


def expire_if_due(booking: Booking) -> bool:
    """For a booking already locked by the caller: marks it expired when its deadline has passed."""
    due = deadline(booking)
    if due is None or clock.now() < due:
        return False
    booking.status, booking.cancelled_at, booking.cancelled_by = "expired", clock.now(), "system"
    if booking.check_in < clock.today():
        booking.cancel_reason = STAY_PASSED
    else:
        booking.cancel_reason = NO_ANSWER if booking.confirmed_at is None else NOT_PAID
    return True


def expire_overdue(db: Session) -> list[int]:
    """Expires every overdue booking in one statement and commits. Returns their ids (to send the emails)."""
    now = clock.now()
    stay_passed = and_(Booking.status.in_(("pending", "confirmed")), Booking.check_in < clock.today())
    no_answer = and_(Booking.status == "pending", Booking.created_at <= now - ANSWER_WITHIN)
    not_paid = and_(Booking.status == "confirmed", Booking.confirmed_at <= now - PAY_WITHIN)
    ids = list(
        db.scalars(
            update(Booking)
            .where(or_(stay_passed, no_answer, not_paid))
            .values(
                status="expired",
                cancelled_at=now,
                cancelled_by="system",
                cancel_reason=case((stay_passed, STAY_PASSED), (no_answer, NO_ANSWER), else_=NOT_PAID),
            )
            .returning(Booking.id)
            .execution_options(synchronize_session=False)
        )
    )
    db.commit()
    return ids


def send_expiry_emails(ids: list[int]) -> None:
    from app.core.database import SessionLocal
    from app.modules.bookings.service import notify

    with SessionLocal() as db:
        for booking in db.scalars(select(Booking).where(Booking.id.in_(ids))):
            notify(db, booking, "expired")


def expire_first(background: BackgroundTasks, db: Session = Depends(get_db)) -> None:
    """Dependency for routes that show or change bookings: overdue ones are expired before the route runs.
    The emails go out after the answer."""
    ids = expire_overdue(db)
    if ids:
        background.add_task(send_expiry_emails, ids)
