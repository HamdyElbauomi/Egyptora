"""model answer time per usage row

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-13 21:00:00

- ai_usage.answer_ms (OBS-003): milliseconds summed over answered calls, so the admin sees the average answer time
  per day, feature and model next to the calls and tokens.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ai_usage", sa.Column("answer_ms", sa.BigInteger(), server_default="0", nullable=False))


def downgrade() -> None:
    op.drop_column("ai_usage", "answer_ms")
