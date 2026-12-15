"""A traveler's own data: download it, or delete the account (PRIV-002). Owner: Person 1.

Export: everything Egyptora keeps about the traveler, as one JSON file (profile, trips with their days and
chats, scans, bookings and payments, reviews, searches, signed-in devices). Secrets (password and token hashes)
are left out; scan photos come as signed links.

Deletion (owner decision 2026-12-13): immediate, after the password is confirmed.
- Refused while a paid stay is still ahead (409): cancel it first, or wait until it ends.
- Bookings still waiting on the company or on payment are cancelled and the company is told.
- Bookings and payments stay for accounting, without the guest's name, phone or note (DB-004).
- Everything else goes: trips (with chats and share links), scans and their photo files, reviews (the company's
  trust score is recomputed), stored searches, queued emails, sessions and email links, the account itself.
- Company and admin accounts are closed by Egyptora on request (a company has offers, payouts and contracts).
"""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import audit
from app.core.jobs import Job
from app.core.legal import CONTACT_EMAIL, Consent
from app.core.storage import delete_file, link_for
from app.modules.accounts.models import User, UserSession
from app.modules.ai_quality.models import NLQuery
from app.modules.bookings.models import Booking
from app.modules.bookings.service import OPEN, anonymise_traveler, load_booking
from app.modules.chat.models import ChatMessage, TripChange
from app.modules.companies.models import Company, Review
from app.modules.companies.service import recompute_trust
from app.modules.payments.models import Payment
from app.modules.places.models import Scan
from app.modules.trips.models import Trip, TripCity, TripDay, TripInterest, TripItem

CONTACT = CONTACT_EMAIL  # one address for privacy questions, also in the policies (PRIV-001)
SECRET_COLUMNS = {"password_hash", "token_hash", "refresh_jti_hash", "previous_jti_hash"}


def _row(obj) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns if c.key not in SECRET_COLUMNS}


def _rows(db: Session, stmt) -> list[dict]:
    return [_row(r) for r in db.scalars(stmt)]


def export_data(db: Session, user: User) -> dict:
    """Everything kept about this account, in plain JSON-friendly dicts."""
    trips = list(db.scalars(select(Trip).where(Trip.user_id == user.id).order_by(Trip.id)))
    trip_ids = [t.id for t in trips]

    def of_trips(model, order):
        return _rows(db, select(model).where(model.trip_id.in_(trip_ids)).order_by(order)) if trip_ids else []

    days = list(db.scalars(select(TripDay).where(TripDay.trip_id.in_(trip_ids)))) if trip_ids else []
    day_ids = [d.id for d in days]
    scans = []
    for scan in db.scalars(select(Scan).where(Scan.user_id == user.id).order_by(Scan.id)):
        scans.append(_row(scan) | {"image_url": link_for(scan.image_url)})
    return {
        "exported_at": clock.now().isoformat(),
        "about": f"Everything Egyptora keeps about your account. Questions: {CONTACT}",
        "profile": _row(user),
        "trips": [_row(t) for t in trips],
        "trip_days": [_row(d) for d in days],
        "trip_items": _rows(db, select(TripItem).where(TripItem.trip_day_id.in_(day_ids))) if day_ids else [],
        "trip_cities": of_trips(TripCity, TripCity.trip_id),
        "trip_interests": of_trips(TripInterest, TripInterest.trip_id),
        "chat_messages": of_trips(ChatMessage, ChatMessage.id),
        "trip_changes": of_trips(TripChange, TripChange.id),
        "scans": scans,
        "bookings": _rows(db, select(Booking).where(Booking.user_id == user.id).order_by(Booking.id)),
        "payments": _rows(db, select(Payment).where(Payment.user_id == user.id).order_by(Payment.id)),
        "reviews": _rows(db, select(Review).where(Review.user_id == user.id).order_by(Review.id)),
        "hotel_searches": [
            {"question": q.question, "created_at": q.created_at}
            for q in db.scalars(select(NLQuery).where(NLQuery.user_id == user.id).order_by(NLQuery.id))
        ],
        "signed_in_devices": _rows(db, select(UserSession).where(UserSession.user_id == user.id)),
        "consents": _rows(db, select(Consent).where(Consent.user_id == user.id).order_by(Consent.id)),
    }


def stays_ahead(db: Session, user_id: int) -> list[int]:
    """Paid bookings whose stay hasn't ended yet."""
    today = clock.today()
    paid = db.scalars(select(Booking).where(Booking.user_id == user_id, Booking.status == "paid"))
    return [b.id for b in paid if b.check_in + timedelta(days=b.nights) >= today]


def delete_account(db: Session, user: User) -> tuple[list[int], list[str]]:
    """Deletes the account as described above. Returns (bookings cancelled, files to delete); the caller commits,
    then deletes the files and tells the companies."""
    if user.role != "traveler":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, f"Company and admin accounts are closed by Egyptora: email {CONTACT}"
        )
    ahead = stays_ahead(db, user.id)
    if ahead:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"You have a paid stay still ahead (booking {', '.join(f'#{i}' for i in ahead)}). Cancel it or wait "
            "until it ends, then delete the account.",
        )
    cancelled = []
    for booking_id in db.scalars(select(Booking.id).where(Booking.user_id == user.id, Booking.status.in_(OPEN))):
        booking = load_booking(db, booking_id, lock=True)
        if booking is not None and booking.status in OPEN:
            booking.status, booking.cancelled_at = "cancelled", clock.now()
            booking.cancel_reason = "The traveler deleted their account"
            booking.cancelled_by, booking.cancelled_by_user_id = "traveler", None
            cancelled.append(booking.id)

    files = list(db.scalars(select(Scan.image_url).where(Scan.user_id == user.id)))
    companies = set(db.scalars(select(Review.company_id).where(Review.user_id == user.id)))
    db.execute(delete(Review).where(Review.user_id == user.id))
    for company in db.scalars(select(Company).where(Company.id.in_(companies))) if companies else []:
        recompute_trust(db, company)
    db.execute(delete(NLQuery).where(NLQuery.user_id == user.id))
    db.execute(delete(Job).where(Job.kind == "email.send", Job.payload["to"].astext == user.email))
    anonymise_traveler(db, user.id)
    audit(db, user, "account.delete", "user", user.id, before={"bookings_cancelled": cancelled}, after=None)
    db.flush()
    db.delete(user)  # trips (chats, share links), scans, sessions and email links go with it
    return cancelled, files


def delete_files(urls: list[str]) -> None:
    for url in urls:
        delete_file(url)
