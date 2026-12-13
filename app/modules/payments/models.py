"""Table: payments. One row per attempt to pay a booking; a booking is paid when one attempt succeeds."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, CreatedAtMixin, IdMixin

PAYMENT_STATUSES = ("pending", "succeeded", "failed", "refunded")


class Payment(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "payments"

    # DB-004: kept for accounting when the traveler deletes their account (user_id becomes NULL)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="RESTRICT"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    amount: Mapped[int] = mapped_column(Integer)  # whole EGP
    currency: Mapped[str] = mapped_column(String(3), default="EGP", server_default="EGP")
    provider: Mapped[str] = mapped_column(String(20))  # fake | paymob
    # our reference sent to the provider, and the provider's transaction id (needed for refunds)
    provider_ref: Mapped[str | None] = mapped_column(String(80), unique=True)
    provider_txn_id: Mapped[str | None] = mapped_column(String(80))
    checkout_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        Enum(*PAYMENT_STATUSES, name="payment_status"), default="pending", server_default="pending"
    )
    failure_reason: Mapped[str | None] = mapped_column(Text)
    # BE-010: paid after the booking closed and the automatic refund failed; the admin refunds it
    refund_due: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
