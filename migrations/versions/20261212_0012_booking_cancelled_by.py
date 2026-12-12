"""who ended a booking

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-12 23:00:00

- bookings.cancelled_by: traveler | company | admin | system, and cancelled_by_user_id (BL-003). Companies and the
  admin can now cancel paid bookings with a full refund, so every ended booking records who ended it.
  Existing rows: cancelled → traveler, rejected → company, expired → system.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bookings", sa.Column("cancelled_by", sa.String(length=20), nullable=True))
    op.add_column(
        "bookings",
        sa.Column(
            "cancelled_by_user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
    )
    op.execute(
        "UPDATE bookings SET cancelled_by = CASE status WHEN 'cancelled' THEN 'traveler' "
        "WHEN 'rejected' THEN 'company' WHEN 'expired' THEN 'system' END "
        "WHERE status IN ('cancelled', 'rejected', 'expired')"
    )


def downgrade() -> None:
    op.drop_column("bookings", "cancelled_by_user_id")
    op.drop_column("bookings", "cancelled_by")
