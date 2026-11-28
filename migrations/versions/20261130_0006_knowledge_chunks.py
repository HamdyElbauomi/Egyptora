"""knowledge chunks for retrieval (RAG)

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-30 14:00:00

- knowledge_chunks: passages of each place's verified info with their embedding (JSON array; no pgvector).
  A cache: rebuilt from places by app/ai/rag/index.py, so it starts empty.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("place_id", sa.BigInteger(), sa.ForeignKey("places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("city_id", sa.BigInteger(), sa.ForeignKey("cities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("embedding", postgresql.JSONB(), nullable=True),
        sa.Column("embedding_model", sa.String(120), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_knowledge_chunks_place_id", "knowledge_chunks", ["place_id"])
    op.create_index("ix_knowledge_chunks_city_id", "knowledge_chunks", ["city_id"])


def downgrade() -> None:
    op.drop_table("knowledge_chunks")
