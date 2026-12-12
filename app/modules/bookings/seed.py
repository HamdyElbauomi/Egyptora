"""Seed: one finished, paid stay for traveler1@egyptora.dev. Owner: Person 1 (sample data only).

Why: reviews come only from paid stays that have ended (BL-001), and a new booking can't be in the past, so a
demo or a local run would have nothing to review. This stay ended two days ago with Sunrise Travel (paid with
the test card provider), so traveler1 can show the review flow on that company's page.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.modules.accounts.models import User
from app.modules.bookings.models import Booking
from app.modules.companies.models import Company
from app.modules.offers.models import Offer
from app.modules.payments.models import Payment

NIGHTS = 2


def seed(db: Session) -> None:
    user = db.scalar(select(User).where(User.email == "traveler1@egyptora.dev"))
    company = db.scalar(
        select(Company).join(User, User.id == Company.owner_user_id).where(User.email == "sunrise@egyptora.dev")
    )
    if user is None or company is None:
        return
    if db.scalar(select(Booking.id).where(Booking.user_id == user.id, Booking.company_id == company.id)):
        return
    offer = db.scalar(select(Offer).where(Offer.company_id == company.id, Offer.status == "active").order_by(Offer.id))
    if offer is None:
        return
    check_in = clock.today() - timedelta(days=NIGHTS + 2)
    paid_at = datetime.now(UTC) - timedelta(days=30)
    booking = Booking(
        user_id=user.id,
        company_id=company.id,
        offer_id=offer.id,
        hotel_id=offer.hotel_id,
        check_in=check_in,
        nights=NIGHTS,
        rooms=1,
        guests=2,
        guest_name=user.name,
        guest_phone="+20 100 000 0000",
        room_type=offer.room_type,
        board=offer.board,
        price_per_night=offer.price_per_night,
        total_price=offer.price_per_night * NIGHTS,
        free_cancellation=offer.free_cancellation,
        cancellation_days=offer.cancellation_days,
        status="paid",
        confirmed_at=paid_at,
        paid_at=paid_at,
    )
    db.add(booking)
    db.flush()
    db.add(
        Payment(
            booking_id=booking.id,
            user_id=user.id,
            amount=booking.total_price,
            provider="fake",
            provider_ref=f"sample-{booking.id}",
            status="succeeded",
            paid_at=paid_at,
        )
    )
    db.flush()
