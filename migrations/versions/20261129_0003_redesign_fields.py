"""fields the redesigned screens need: travelers, company city, offer board and airport pickup

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-29 10:00:00

- trips.travelers: how many people go (costs stay per person). Old trips get 1.
- companies.city: where the company is based, asked at sign-up and shown on its page.
- offers.board (room only, breakfast, half board, all inclusive) and offers.airport_pickup.
  Old offers get "breakfast" or "room only" from breakfast_included, which stays in step with the board.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BOARDS = ("room_only", "breakfast", "half_board", "all_inclusive")


def upgrade() -> None:
    op.add_column("trips", sa.Column("travelers", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("companies", sa.Column("city", sa.String(80), nullable=True))

    board = postgresql.ENUM(*BOARDS, name="offer_board")
    board.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "offers",
        sa.Column(
            "board",
            postgresql.ENUM(*BOARDS, name="offer_board", create_type=False),
            nullable=False,
            server_default="room_only",
        ),
    )
    op.add_column("offers", sa.Column("airport_pickup", sa.Boolean(), nullable=False, server_default="false"))
    op.execute("UPDATE offers SET board = 'breakfast' WHERE breakfast_included")


def downgrade() -> None:
    op.drop_column("offers", "airport_pickup")
    op.drop_column("offers", "board")
    postgresql.ENUM(name="offer_board").drop(op.get_bind(), checkfirst=True)
    op.drop_column("companies", "city")
    op.drop_column("trips", "travelers")
