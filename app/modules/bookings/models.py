"""Table: bookings. A traveler asks a company for an offer's room on given dates.

    pending ──company confirms──> confirmed ──traveler pays──> paid
       │                             │                          │
       └──company rejects / traveler cancels──> rejected / cancelled <── traveler cancels (refund if allowed)

The company confirms first because Egyptora doesn't track room stock: confirming is the company saying
"we have the room". The price and cancellation policy are copied at booking time, so later offer edits
don't change a booking.
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, CreatedAtMixin, IdMixin

BOOKING_STATUSES = ("pending", "confirmed", "paid", "rejected", "cancelled", "expired")


class Booking(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "bookings"

    # DB-004: a booking is a financial record. Deleting the traveler's account keeps it, anonymised (user_id NULL,
    # guest details removed); a hotel or company with bookings can't be deleted.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), index=True)
    offer_id: Mapped[int | None] = mapped_column(ForeignKey("offers.id", ondelete="SET NULL"), index=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="RESTRICT"), index=True)
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("trips.id", ondelete="SET NULL"), index=True)

    check_in: Mapped[date] = mapped_column(Date)
    nights: Mapped[int] = mapped_column(Integer)
    rooms: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    guests: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    guest_name: Mapped[str] = mapped_column(String(120))
    guest_phone: Mapped[str] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(Text)

    # copied from the offer when booking
    room_type: Mapped[str] = mapped_column(String(60))
    board: Mapped[str] = mapped_column(String(20))
    price_per_night: Mapped[int] = mapped_column(Integer)
    total_price: Mapped[int] = mapped_column(Integer)  # price_per_night x nights x rooms, whole EGP
    free_cancellation: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    cancellation_days: Mapped[int | None] = mapped_column(Integer)

    status: Mapped[str] = mapped_column(
        Enum(*BOOKING_STATUSES, name="booking_status"), default="pending", server_default="pending", index=True
    )
    reject_reason: Mapped[str | None] = mapped_column(Text)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # who ended it (BL-003): traveler | company | admin | system (expiry), and which account
    cancelled_by: Mapped[str | None] = mapped_column(String(20))
    cancelled_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
