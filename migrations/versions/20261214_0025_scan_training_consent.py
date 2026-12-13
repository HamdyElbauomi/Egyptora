"""scan training consent

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-14 02:30:00

- scans.training_ok (PRIV-005): the traveler allowed this photo to be used to improve monument recognition. Off
  by default and for every existing scan: no earlier photo was given with that consent.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("scans", sa.Column("training_ok", sa.Boolean(), server_default="false", nullable=False))


def downgrade() -> None:
    op.drop_column("scans", "training_ok")
