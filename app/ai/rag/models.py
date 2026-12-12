"""Table: knowledge_chunks. Short passages cut from each place's verified info, with their embedding.

It is a cache: index.py rebuilds a place's passages whenever its text changes, so nobody edits this table.
Vectors are stored as JSON arrays (the database has no pgvector); similarity is computed in Python,
which is fast enough for a few thousand passages.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdMixin


class KnowledgeChunk(IdMixin, Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (UniqueConstraint("place_id", "position", name="uq_knowledge_chunk_place_position"),)

    place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), index=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    # hash of the place text the passage came from: when it changes, the place's passages are rebuilt
    source_hash: Mapped[str] = mapped_column(String(64))
    embedding: Mapped[list | None] = mapped_column(JSONB)
    embedding_model: Mapped[str | None] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
