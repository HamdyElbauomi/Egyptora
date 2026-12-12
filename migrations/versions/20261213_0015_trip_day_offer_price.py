"""trip nights keep the price they were chosen at

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-13 00:30:00

- trip_days.offer_price (BL-006): the offer's price per night when the traveler chose it. Trip totals use it, so
  a company changing its price no longer changes saved trips; the trip shows the new price as a notice instead.
  Existing nights take the offer's current price.
- trip_days.removed_offer: set when the company deletes the offer a night used ("Alpha Inn, Double, from
  Sunrise Travel"), so the trip says so instead of the hotel silently disappearing. Cleared when another is chosen.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("trip_days", sa.Column("offer_price", sa.Integer(), nullable=True))
    op.add_column("trip_days", sa.Column("removed_offer", sa.Text(), nullable=True))
    op.execute(
        "UPDATE trip_days SET offer_price = offers.price_per_night FROM offers WHERE offers.id = trip_days.offer_id"
    )


def downgrade() -> None:
    op.drop_column("trip_days", "removed_offer")
    op.drop_column("trip_days", "offer_price")
