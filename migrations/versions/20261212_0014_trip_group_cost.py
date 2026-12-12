"""trip cost for the whole group

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-12 23:50:00

- trips.group_cost (BL-004): what the whole group pays. Owner decision: rooms of two, so rooms = travelers / 2
  rounded up; hotels cost price x rooms per night, tickets and extras cost the item price per traveler.
  trips.total_cost stays the per-person estimate (budget_total is per person) and is now group_cost / travelers,
  rounded up, instead of counting a whole room for each person.
  Existing trips are recalculated here with the same rule.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("trips", sa.Column("group_cost", sa.Integer(), nullable=False, server_default="0"))
    op.execute(
        """
        WITH parts AS (
            SELECT t.id,
                   GREATEST(t.travelers, 1) AS people,
                   COALESCE((SELECT SUM(i.cost) FROM trip_items i JOIN trip_days d ON d.id = i.trip_day_id
                             WHERE d.trip_id = t.id), 0) AS items,
                   COALESCE((SELECT SUM(o.price_per_night) FROM trip_days d JOIN offers o ON o.id = d.offer_id
                             WHERE d.trip_id = t.id), 0) AS nights
            FROM trips t
        ), totals AS (
            SELECT id, people, items * people + nights * ((people + 1) / 2) AS grp FROM parts
        )
        UPDATE trips SET group_cost = totals.grp, total_cost = (totals.grp + totals.people - 1) / totals.people
        FROM totals WHERE trips.id = totals.id
        """
    )


def downgrade() -> None:
    op.drop_column("trips", "group_cost")
