"""AI switch per account

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-14 01:30:00

- users.ai_enabled (PRIV-003): a traveler may turn the AI off; nothing they write or photograph is then sent to
  the model provider and every feature answers with its rules. On by default.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("ai_enabled", sa.Boolean(), server_default="true", nullable=False))


def downgrade() -> None:
    op.drop_column("users", "ai_enabled")
