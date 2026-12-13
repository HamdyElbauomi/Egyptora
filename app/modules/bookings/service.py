"""Booking rules shared by the traveler, company and admin routes, and by payments."""

from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import clock, events
from app.core.mailer import send_email
from app.modules.accounts.models import User
from app.modules.bookings.expiry import deadline, expire_if_due
from app.modules.bookings.models import Booking
from app.modules.bookings.schemas import BookingIn, BookingOut, BookingPaymentOut
from app.modules.catalog.models import City
from app.modules.companies.models import Company
from app.modules.hotels.models import Hotel
from app.modules.offers.models import Offer
from app.modules.offers.service import live_conditions
from app.modules.payments.models import Payment
from app.modules.trips.models import Trip

OPEN = ("pending", "confirmed")  # still waiting on the company or on payment


def now() -> datetime:
    return datetime.now(UTC)


def free_cancellation_until(booking: Booking) -> date | None:
    """The last day a traveler can cancel and get everything back. "Free cancellation" with no number of days
    means up to the day before check-in."""
    if not booking.free_cancellation:
        return None
    return booking.check_in - timedelta(days=max(booking.cancellation_days or 1, 1))


def is_refundable(booking: Booking, today: date | None = None) -> bool:
    until = free_cancellation_until(booking)
    return until is not None and (today or clock.today()) <= until


def load_booking(db: Session, booking_id: int, *, lock: bool = False) -> Booking | None:
    """lock=True before changing a booking's status (BE-003): the row stays locked until the commit, so a second
    request for the same booking (company reject, traveler cancel, payment callback) waits and then sees the new
    status instead of both passing their checks. Always lock the booking before its payments."""
    if not lock:
        return db.get(Booking, booking_id)
    return db.get(Booking, booking_id, with_for_update=True, populate_existing=True)


def get_own_booking(db: Session, user: User, booking_id: int, *, lock: bool = False) -> Booking:
    """Another traveler's booking looks exactly like a missing one (404)."""
    booking = load_booking(db, booking_id, lock=lock)
    if booking is None or booking.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Booking {booking_id} not found")
    return booking


def get_company_booking(db: Session, company: Company, booking_id: int, *, lock: bool = False) -> Booking:
    booking = load_booking(db, booking_id, lock=lock)
    if booking is None or booking.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Booking {booking_id} not found")
    return booking


def conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def same_open_booking(db: Session, user: User, body: BookingIn) -> Booking | None:
    """BE-004: the traveler's open request for the same offer, dates and rooms, if there is one. A double click or
    a retry after a lost answer gets that booking back instead of a second request to the company.
    Locks the traveler's row first, so two copies sent at the same moment are handled one after the other."""
    db.get(User, user.id, with_for_update=True, populate_existing=True)
    return db.scalar(
        select(Booking).where(
            Booking.user_id == user.id,
            Booking.offer_id == body.offer_id,
            Booking.check_in == body.check_in,
            Booking.nights == body.nights,
            Booking.rooms == body.rooms,
            Booking.status.in_(OPEN),
        )
    )


def create_booking(db: Session, user: User, body: BookingIn) -> Booking:
    if not user.email_verified:  # SEC-013: booking updates go to this address, so it must be real
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Confirm your email address before booking")
    row = db.execute(
        select(Offer, Company)
        .join(Company, Company.id == Offer.company_id)
        .where(Offer.id == body.offer_id, live_conditions())
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This offer is not available any more")
    offer, company = row
    if body.check_in < clock.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Check-in can't be in the past")
    last_night = body.check_in + timedelta(days=body.nights - 1)
    if offer.valid_from and body.check_in < offer.valid_from:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"This offer starts on {offer.valid_from}")
    if offer.valid_to and last_night > offer.valid_to:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"This offer ends on {offer.valid_to}")
    if body.trip_id is not None:
        trip = db.get(Trip, body.trip_id)
        if trip is None or trip.user_id != user.id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown trip_id: {body.trip_id}")

    booking = Booking(
        user_id=user.id,
        company_id=company.id,
        offer_id=offer.id,
        hotel_id=offer.hotel_id,
        trip_id=body.trip_id,
        check_in=body.check_in,
        nights=body.nights,
        rooms=body.rooms,
        guests=body.guests,
        guest_name=body.guest_name.strip(),
        guest_phone=body.guest_phone.strip(),
        note=(body.note or "").strip() or None,
        room_type=offer.room_type,
        board=offer.board,
        price_per_night=offer.price_per_night,
        total_price=offer.price_per_night * body.nights * body.rooms,
        free_cancellation=offer.free_cancellation,
        cancellation_days=offer.cancellation_days,
    )
    db.add(booking)
    db.flush()
    return booking


def confirm(booking: Booking) -> None:
    expire_if_due(booking)  # the 24 hours to answer are over: too late to confirm (BL-002)
    if booking.status != "pending":
        raise conflict(f"Booking is {booking.status}; only pending bookings can be confirmed")
    booking.status, booking.confirmed_at = "confirmed", now()


def reject(booking: Booking, reason: str, by: User | None = None) -> None:
    if booking.status not in OPEN:
        raise conflict(f"Booking is {booking.status}; only pending or unpaid confirmed bookings can be rejected")
    booking.status, booking.reject_reason, booking.cancelled_at = "rejected", reason.strip(), now()
    booking.cancelled_by, booking.cancelled_by_user_id = "company", by.id if by else None


def cancel(db: Session, booking: Booking, reason: str | None, accept_no_refund: bool) -> bool:
    """Cancels for the traveler. Returns True when a payment was refunded."""
    from app.modules.payments.service import refund_booking

    if booking.status not in (*OPEN, "paid"):
        raise conflict(f"Booking is already {booking.status}")
    if booking.check_in <= clock.today() and booking.status == "paid":
        raise conflict("The stay has started; contact the company to change it")
    refunded = False
    if booking.status == "paid":
        if is_refundable(booking):
            refund_booking(db, booking)
            refunded = True
        elif not accept_no_refund:
            raise conflict(
                "Free cancellation has ended for this booking, so it can't be refunded. "
                "Send accept_no_refund=true to cancel anyway."
            )
    booking.status, booking.cancel_reason, booking.cancelled_at = "cancelled", (reason or "").strip() or None, now()
    booking.cancelled_by, booking.cancelled_by_user_id = "traveler", booking.user_id
    return refunded


def cancel_by_staff(db: Session, booking: Booking, reason: str, by: User, role: str) -> bool:
    """BL-003 (owner decision 2026-12-12): the company or the admin cancels, with a reason, and a paid booking is
    refunded in full whatever the cancellation policy (it isn't the traveler's choice). The booking must be locked.
    The company can cancel a paid booking until the stay ends (unpaid ones it rejects); the admin can cancel any
    booking that isn't already closed. Returns True when a payment was refunded; a refund the provider refuses is
    a 502 and changes nothing."""
    from app.modules.payments.service import refund_booking

    if role == "company":
        if booking.status in OPEN:
            raise conflict("This booking isn't paid yet: reject it instead")
        if booking.status != "paid":
            raise conflict(f"Booking is {booking.status}")
        if booking.check_in + timedelta(days=booking.nights) <= clock.today():
            raise conflict("The stay has ended; ask the Egyptora team if something needs to change")
    elif booking.status not in (*OPEN, "paid"):
        raise conflict(f"Booking is already {booking.status}")
    refunded = booking.status == "paid"
    if refunded:
        refund_booking(db, booking)
    booking.status, booking.cancel_reason, booking.cancelled_at = "cancelled", reason.strip(), now()
    booking.cancelled_by, booking.cancelled_by_user_id = role, by.id
    return refunded


def mark_paid(booking: Booking) -> None:
    booking.status, booking.paid_at = "paid", now()


def to_booking_out(db: Session, booking: Booking) -> BookingOut:
    return to_booking_outs(db, [booking])[0]


def to_booking_outs(db: Session, bookings: list[Booking]) -> list[BookingOut]:
    """PERF-003: three queries for any number of bookings (hotels with cities, companies, payments), not three
    per booking."""
    if not bookings:
        return []
    hotel_ids, company_ids = {b.hotel_id for b in bookings}, {b.company_id for b in bookings}
    hotels = {
        h: (hotel, city)
        for h, hotel, city in db.execute(
            select(Hotel.id, Hotel.name, City.name).join(City, City.id == Hotel.city_id).where(Hotel.id.in_(hotel_ids))
        )
    }
    companies = dict(db.execute(select(Company.id, Company.name).where(Company.id.in_(company_ids))).all())
    payments: dict[int, list[Payment]] = {b.id: [] for b in bookings}
    for p in db.scalars(select(Payment).where(Payment.booking_id.in_(payments)).order_by(Payment.id)):
        payments[p.booking_id].append(p)
    return [_booking_out(b, *hotels[b.hotel_id], companies.get(b.company_id), payments[b.id]) for b in bookings]


def _booking_out(
    booking: Booking, hotel_name: str, city_name: str, company_name: str | None, payments: list[Payment]
) -> BookingOut:
    return BookingOut(
        id=booking.id,
        status=booking.status,
        offer_id=booking.offer_id,
        hotel_id=booking.hotel_id,
        hotel_name=hotel_name,
        city_name=city_name,
        company_id=booking.company_id,
        company_name=company_name,
        trip_id=booking.trip_id,
        check_in=booking.check_in,
        check_out=booking.check_in + timedelta(days=booking.nights),
        nights=booking.nights,
        rooms=booking.rooms,
        guests=booking.guests,
        guest_name=booking.guest_name,
        guest_phone=booking.guest_phone,
        note=booking.note,
        room_type=booking.room_type,
        board=booking.board,
        price_per_night=booking.price_per_night,
        total_price=booking.total_price,
        free_cancellation=booking.free_cancellation,
        cancellation_days=booking.cancellation_days,
        free_cancellation_until=free_cancellation_until(booking),
        reject_reason=booking.reject_reason,
        cancel_reason=booking.cancel_reason,
        created_at=booking.created_at,
        confirmed_at=booking.confirmed_at,
        paid_at=booking.paid_at,
        cancelled_at=booking.cancelled_at,
        cancelled_by=booking.cancelled_by,
        payments=[
            BookingPaymentOut(id=p.id, status=p.status, provider=p.provider, amount=p.amount, created_at=p.created_at)
            for p in payments
        ],
        expires_at=deadline(booking),
        can_pay=booking.status == "confirmed",
        can_cancel=booking.status in OPEN or (booking.status == "paid" and booking.check_in > clock.today()),
    )


# ---------- emails ----------


def _people(db: Session, booking: Booking) -> tuple[str | None, str | None, str, str]:
    traveler = db.scalar(select(User.email).where(User.id == booking.user_id))
    company_name, owner = db.execute(
        select(Company.name, User.email)
        .join(User, User.id == Company.owner_user_id)
        .where(Company.id == booking.company_id)
    ).one()
    hotel = db.scalar(select(Hotel.name).where(Hotel.id == booking.hotel_id)) or "the hotel"
    return traveler, owner, company_name, hotel


def notify(db: Session, booking: Booking, event: str) -> None:
    """Emails the traveler and/or the company about a change. Call after commit."""
    traveler, owner, company_name, hotel = _people(db, booking)
    stay = f"{hotel}, {booking.room_type}, {booking.check_in} for {booking.nights} night(s), {booking.total_price} EGP"
    ref = f"Booking #{booking.id}"
    events.event(f"booking.{event}", booking_id=booking.id, company_id=booking.company_id)  # OBS-002 metrics

    def tell(to: str | None, subject: str, body: str) -> None:
        send_email(to, subject, body, template=f"booking.{event}")  # the log names the event, not the content

    if event == "created":
        tell(
            owner,
            f"New booking request: {ref}",
            f"{booking.guest_name} asks for {stay}.\nConfirm or reject it in the Egyptora company portal.",
        )
        tell(
            traveler,
            f"We sent your request to {company_name}: {ref}",
            f"{stay}.\nYou can pay as soon as {company_name} confirms the room.",
        )
    elif event == "confirmed":
        tell(traveler, f"{company_name} confirmed your room: {ref}", f"{stay}.\nPay in Egyptora to finish.")
    elif event == "rejected":
        tell(
            traveler,
            f"{company_name} couldn't take your booking: {ref}",
            f"{stay}.\nReason: {booking.reject_reason}\nOther companies may sell the same hotel.",
        )
    elif event == "paid":
        tell(traveler, f"Paid, you're booked: {ref}", f"{stay}.\nShow this email at check-in.")
        tell(owner, f"Booking paid: {ref}", f"{booking.guest_name} paid for {stay}.")
    elif event == "expired":
        tell(traveler, f"Booking expired: {ref}", f"{stay}.\n{booking.cancel_reason}. Nothing was charged.")
        if booking.confirmed_at is None:
            tell(owner, f"Booking request expired: {ref}", f"{stay}.\nIt wasn't answered within 24 hours.")
        else:
            tell(owner, f"Unpaid booking expired: {ref}", f"{stay}.\nThe room is free again.")
    elif event in ("cancelled_by_company", "cancelled_by_admin"):
        by = company_name if event == "cancelled_by_company" else "The Egyptora team"
        refund = "Your payment is refunded in full." if booking.paid_at else "Nothing was charged."
        tell(
            traveler,
            f"{by} cancelled your booking: {ref}",
            f"{stay}.\nReason: {booking.cancel_reason}\n{refund} We're sorry for the trouble.",
        )
        if event == "cancelled_by_admin":
            tell(owner, f"Egyptora cancelled a booking: {ref}", f"{stay}.\nReason: {booking.cancel_reason}")
    elif event == "cancelled":
        tell(
            owner,
            f"Booking cancelled by the traveler: {ref}",
            f"{stay}.\nReason: {booking.cancel_reason or 'not given'}",
        )
        tell(traveler, f"Booking cancelled: {ref}", f"{stay}.")


DELETED_TRAVELER = "Deleted traveler"


def anonymise_traveler(db: Session, user_id: int) -> int:
    """DB-004: before a traveler's account is deleted, their bookings and payments stay (they are the company's and
    Egyptora's financial records) but lose everything that identifies the person: guest name and phone, the note,
    the link to the account. Returns how many bookings were anonymised. The caller commits."""
    bookings = db.execute(
        update(Booking)
        .where(Booking.user_id == user_id)
        .values(user_id=None, guest_name=DELETED_TRAVELER, guest_phone="-", note=None)
        .returning(Booking.id)
    ).all()
    db.execute(update(Payment).where(Payment.user_id == user_id).values(user_id=None))
    return len(bookings)
