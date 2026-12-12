"""model usage per day

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-12 23:59:30

- ai_usage (AI-001): per Cairo day, feature and model: calls answered, failed, skipped (breaker, busy or over
  LLM_DAILY_LIMIT) and tokens. Read by the admin's AI quality page and the daily limit.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_usage",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("feature", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        *[
            sa.Column(name, sa.Integer(), nullable=False, server_default="0")
            for name in ("calls", "failures", "skipped", "prompt_tokens", "completion_tokens")
        ],
        sa.PrimaryKeyConstraint("day", "feature", "model"),
    )


def downgrade() -> None:
    op.drop_table("ai_usage")
