"""bookings and payments

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-30 12:00:00

- bookings: a traveler's request for an offer's room on given dates. The company confirms, then the traveler
  pays. Price and cancellation policy are copied from the offer at booking time.
- payments: one row per attempt to pay a booking (fake test provider or Paymob).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BOOKING_STATUSES = ("pending", "confirmed", "paid", "rejected", "cancelled")
PAYMENT_STATUSES = ("pending", "succeeded", "failed", "refunded")


def timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    booking_status = postgresql.ENUM(*BOOKING_STATUSES, name="booking_status")
    payment_status = postgresql.ENUM(*PAYMENT_STATUSES, name="payment_status")
    booking_status.create(op.get_bind(), checkfirst=True)
    payment_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "bookings",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("company_id", sa.BigInteger(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("offer_id", sa.BigInteger(), sa.ForeignKey("offers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("hotel_id", sa.BigInteger(), sa.ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trip_id", sa.BigInteger(), sa.ForeignKey("trips.id", ondelete="SET NULL"), nullable=True),
        sa.Column("check_in", sa.Date(), nullable=False),
        sa.Column("nights", sa.Integer(), nullable=False),
        sa.Column("rooms", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("guests", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("guest_name", sa.String(120), nullable=False),
        sa.Column("guest_phone", sa.String(40), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("room_type", sa.String(60), nullable=False),
        sa.Column("board", sa.String(20), nullable=False),
        sa.Column("price_per_night", sa.Integer(), nullable=False),
        sa.Column("total_price", sa.Integer(), nullable=False),
        sa.Column("free_cancellation", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cancellation_days", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(*BOOKING_STATUSES, name="booking_status", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        *timestamps(),
    )
    op.create_index("ix_bookings_user_id", "bookings", ["user_id"])
    op.create_index("ix_bookings_company_id", "bookings", ["company_id"])
    op.create_index("ix_bookings_trip_id", "bookings", ["trip_id"])
    op.create_index("ix_bookings_status", "bookings", ["status"])

    op.create_table(
        "payments",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("booking_id", sa.BigInteger(), sa.ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="EGP"),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("provider_ref", sa.String(80), nullable=True, unique=True),
        sa.Column("provider_txn_id", sa.String(80), nullable=True),
        sa.Column("checkout_url", sa.Text(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(*PAYMENT_STATUSES, name="payment_status", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=True),
        *timestamps(),
    )
    op.create_index("ix_payments_booking_id", "payments", ["booking_id"])
    op.create_index("ix_payments_user_id", "payments", ["user_id"])


def downgrade() -> None:
    op.drop_table("payments")
    op.drop_table("bookings")
    postgresql.ENUM(name="payment_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="booking_status").drop(op.get_bind(), checkfirst=True)
