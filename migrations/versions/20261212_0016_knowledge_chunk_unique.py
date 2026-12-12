"""one passage per place and position

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-12 23:59:00

- knowledge_chunks: UNIQUE (place_id, position) (AI-006). Two requests rebuilding the same place at once could
  store its passages twice; the index is now built when places are saved, and the database refuses duplicates.
  Duplicates already stored are removed first (the lowest id of each pair stays).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM knowledge_chunks a USING knowledge_chunks b "
        "WHERE a.place_id = b.place_id AND a.position = b.position AND a.id > b.id"
    )
    op.create_unique_constraint("uq_knowledge_chunk_place_position", "knowledge_chunks", ["place_id", "position"])


def downgrade() -> None:
    op.drop_constraint("uq_knowledge_chunk_place_position", "knowledge_chunks", type_="unique")
