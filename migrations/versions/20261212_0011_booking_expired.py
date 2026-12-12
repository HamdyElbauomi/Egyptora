"""bookings can expire

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-12 21:00:00

- booking_status gets "expired" (BL-002): a request the company didn't answer within 24 hours, a confirmed
  booking not paid within 24 hours, or either one once its check-in day has passed.
  Downgrade turns expired bookings into cancelled ones (keeping the reason) and removes the value.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = ("pending", "confirmed", "paid", "rejected", "cancelled")


def upgrade() -> None:
    # committed on its own: PostgreSQL refuses to use a new enum value in the transaction that added it, and a
    # fresh database runs every migration in one transaction (0012 already uses 'expired')
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE booking_status ADD VALUE IF NOT EXISTS 'expired'")


def downgrade() -> None:
    op.execute("UPDATE bookings SET status = 'cancelled' WHERE status = 'expired'")
    op.execute("ALTER TYPE booking_status RENAME TO booking_status_old")
    values = ", ".join(f"'{v}'" for v in OLD)
    op.execute(f"CREATE TYPE booking_status AS ENUM ({values})")
    op.execute("ALTER TABLE bookings ALTER COLUMN status DROP DEFAULT")
    op.execute("ALTER TABLE bookings ALTER COLUMN status TYPE booking_status USING status::text::booking_status")
    op.execute("ALTER TABLE bookings ALTER COLUMN status SET DEFAULT 'pending'")
    op.execute("DROP TYPE booking_status_old")
