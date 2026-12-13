"""Feature T13 · Book a hotel offer (traveler)."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import legal
from app.core.database import get_db
from app.core.deps import require_role
from app.core.rate_limit import by_user
from app.modules.accounts.models import User
from app.modules.bookings.expiry import expire_first
from app.modules.bookings.models import Booking
from app.modules.bookings.schemas import BookingIn, BookingOut, BookingStatus, CancelIn
from app.modules.bookings.service import (
    cancel,
    create_booking,
    get_own_booking,
    notify,
    same_open_booking,
    to_booking_out,
    to_booking_outs,
)

router = APIRouter(prefix="/bookings", tags=["T13 · Bookings"], dependencies=[Depends(expire_first)])
traveler = require_role("traveler")


@router.post(
    "",
    response_model=BookingOut,
    status_code=201,
    responses={200: {"model": BookingOut, "description": "The same request is already open: that booking"}},
    dependencies=[Depends(by_user("booking"))],
)
def book(
    body: BookingIn, response: Response, user: User = Depends(traveler), db: Session = Depends(get_db)
) -> BookingOut:
    """Why: the traveler asks the company for this offer's room on these dates.
    The price and cancellation policy are copied now, so later offer changes don't touch the booking.
    400 when the offer isn't live any more, the dates are in the past or outside the offer's valid dates.
    Then: status "pending" until the company confirms (it gets an email); after that, POST /bookings/{id}/pay.
    Sending the same request again (same offer, check-in, nights and rooms) while it is still open returns that
    booking with 200 instead of a second one, so double clicks and retries are safe."""
    existing = same_open_booking(db, user, body)
    if existing is not None:
        db.commit()  # ends the lock taken while looking
        response.status_code = 200
        return to_booking_out(db, existing)
    booking = create_booking(db, user, body)
    legal.record(db, user.id, "booking", booking.id)  # PRIV-001: the policy version this booking was made under
    db.commit()
    notify(db, booking, "created")
    return to_booking_out(db, booking)


@router.get("", response_model=list[BookingOut])
def my_bookings(
    status: BookingStatus | None = None,
    trip_id: int | None = Query(None, description="Only the stays of this trip"),
    user: User = Depends(traveler),
    db: Session = Depends(get_db),
) -> list[BookingOut]:
    """Why: "My bookings": every stay the traveler asked for, soonest check-in first."""
    stmt = select(Booking).where(Booking.user_id == user.id).order_by(Booking.check_in, Booking.id)
    if status:
        stmt = stmt.where(Booking.status == status)
    if trip_id is not None:
        stmt = stmt.where(Booking.trip_id == trip_id)
    return to_booking_outs(db, list(db.scalars(stmt)))


@router.get("/{booking_id}", response_model=BookingOut)
def one_booking(booking_id: int, user: User = Depends(traveler), db: Session = Depends(get_db)) -> BookingOut:
    """Why: the booking page: status, price, cancellation date and payments."""
    return to_booking_out(db, get_own_booking(db, user, booking_id))


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: int, body: CancelIn, user: User = Depends(traveler), db: Session = Depends(get_db)
) -> BookingOut:
    """Why: plans change. Pending and confirmed (unpaid) bookings cancel at no cost.
    A paid booking is refunded in full up to free_cancellation_until. After that date, or when the offer had no
    free cancellation, it answers 409 unless accept_no_refund=true (cancelled, no refund).
    409 once the stay has started. The company gets an email."""
    booking = get_own_booking(db, user, booking_id, lock=True)
    cancel(db, booking, body.reason, body.accept_no_refund)
    db.commit()
    notify(db, booking, "cancelled")
    return to_booking_out(db, booking)
