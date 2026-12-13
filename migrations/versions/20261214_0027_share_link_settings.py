"""share link settings

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-14 03:30:00

- SEC-016: trips.share_include_notes (the stops' notes are in the shared link only when the owner chooses, off for
  existing links too) and trips.share_expires_at (a link can stop working by itself).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("trips", sa.Column("share_include_notes", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("trips", sa.Column("share_expires_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("trips", "share_expires_at")
    op.drop_column("trips", "share_include_notes")
