"""audit trail retention

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-14 03:00:00

- PRIV-004: rows of audit_events older than 2 years may be deleted (the retention period, by the daily clean-up
  job). Everything else stays append-only.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _function(allow_old: bool) -> str:
    expired = (
        "IF TG_OP = 'DELETE' AND OLD.created_at < now() - interval '2 years' THEN RETURN OLD; END IF;"
        if allow_old
        else ""
    )
    return f"""
        CREATE OR REPLACE FUNCTION audit_events_append_only() RETURNS trigger AS $$
        BEGIN
            {expired}
            RAISE EXCEPTION 'audit_events is append-only';
        END;
        $$ LANGUAGE plpgsql;
    """


def upgrade() -> None:
    op.execute(_function(allow_old=True))


def downgrade() -> None:
    op.execute(_function(allow_old=False))
