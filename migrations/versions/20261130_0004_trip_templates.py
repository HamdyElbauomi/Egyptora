"""ready-made trips for the landing page

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30 10:00:00

- trip_templates: the admin's ready-made trips (title, summary, days, budget, photo, order, shown or hidden).
- trip_template_cities (in visiting order) and trip_template_interests.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trip_templates",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column(
            "budget_level",
            postgresql.ENUM("low", "mid", "high", name="budget_level", create_type=False),
            nullable=False,
            server_default="mid",
        ),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "trip_template_cities",
        sa.Column(
            "template_id", sa.BigInteger(), sa.ForeignKey("trip_templates.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("city_id", sa.BigInteger(), sa.ForeignKey("cities.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "trip_template_interests",
        sa.Column(
            "template_id", sa.BigInteger(), sa.ForeignKey("trip_templates.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("interest_id", sa.BigInteger(), sa.ForeignKey("interests.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("trip_template_interests")
    op.drop_table("trip_template_cities")
    op.drop_table("trip_templates")
