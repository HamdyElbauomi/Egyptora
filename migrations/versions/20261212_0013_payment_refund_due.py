"""payments that need a refund by hand

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-12 23:30:00

- payments.refund_due (BE-010): money arrived for a booking that was already closed (cancelled, rejected,
  expired or paid by another attempt) and the automatic refund failed. The admin sees these and retries.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("refund_due", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    # payments already in that state: succeeded, with the "refund failed" note settle() wrote
    op.execute("UPDATE payments SET refund_due = true WHERE status = 'succeeded' AND failure_reason LIKE 'Paid after%'")


def downgrade() -> None:
    op.drop_column("payments", "refund_due")
