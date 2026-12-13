"""keep bookings and payments when accounts, hotels or companies go

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-13 23:00:00

- DB-004: bookings.user_id and payments.user_id become nullable with ON DELETE SET NULL (they were CASCADE:
  deleting an account deleted its bookings and payments, which must be kept for accounting). The account
  deletion anonymises them first (PRIV-002).
- bookings.hotel_id, bookings.company_id and payments.booking_id become RESTRICT: a hotel, company or booking
  with financial records can't be deleted by accident.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHANGES = [  # table, column, referred table, new rule, old rule
    ("bookings", "user_id", "users", "SET NULL", "CASCADE"),
    ("bookings", "company_id", "companies", "RESTRICT", "CASCADE"),
    ("bookings", "hotel_id", "hotels", "RESTRICT", "CASCADE"),
    ("payments", "user_id", "users", "SET NULL", "CASCADE"),
    ("payments", "booking_id", "bookings", "RESTRICT", "CASCADE"),
]


def _set(rule_index: int) -> None:
    for table, column, referred, *rules in CHANGES:
        name = f"{table}_{column}_fkey"
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(name, table, referred, [column], ["id"], ondelete=rules[rule_index])


def upgrade() -> None:
    op.alter_column("bookings", "user_id", existing_type=sa.BigInteger(), nullable=True)
    op.alter_column("payments", "user_id", existing_type=sa.BigInteger(), nullable=True)
    _set(0)


def downgrade() -> None:
    _set(1)
    op.execute("DELETE FROM payments WHERE user_id IS NULL")
    op.execute("DELETE FROM bookings WHERE user_id IS NULL")
    op.alter_column("payments", "user_id", existing_type=sa.BigInteger(), nullable=False)
    op.alter_column("bookings", "user_id", existing_type=sa.BigInteger(), nullable=False)
