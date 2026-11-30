"""reviews come from finished, paid bookings

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01 01:00:00

- reviews.booking_id: the paid stay a review is about (BL-001). One review per booking.
  Older reviews keep trip_id and have no booking.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reviews", sa.Column("booking_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(None, "reviews", "bookings", ["booking_id"], ["id"], ondelete="SET NULL")
    op.create_unique_constraint("uq_review_once_per_booking", "reviews", ["booking_id"])


def downgrade() -> None:
    op.drop_constraint("uq_review_once_per_booking", "reviews", type_="unique")
    op.drop_constraint("reviews_booking_id_fkey", "reviews", type_="foreignkey")
    op.drop_column("reviews", "booking_id")
