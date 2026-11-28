"""retrieve(): the passages of verified info that best answer a question.

With embeddings on (USE_LLM=true, a key, USE_EMBEDDINGS=true), the question and passages are compared by
meaning (cosine similarity of embeddings), so an Arabic question finds English passages too. Otherwise, or
when the embedding API fails, passages are ranked by shared words, which works offline and in tests.

Used by place Q&A ("Ask more") and by the trip chat for questions about places.
"""

import logging
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag.index import embed_missing, embeddings_on, sync
from app.ai.rag.models import KnowledgeChunk
from app.core.config import settings
from app.core.database import SessionLocal

log = logging.getLogger("egyptora.rag")

# Passages less similar than this to the question are dropped (semantic search).
MIN_SIMILARITY = 0.2


@dataclass
class Hit:
    place_id: int
    text: str
    score: float


@dataclass
class Retrieval:
    hits: list[Hit]
    method: str  # "semantic" | "keywords"


def keywords(text: str) -> set[str]:
    from app.ai.place_qa import keywords as words

    return words(text)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def refresh(place_ids: list[int] | None, city_ids: list[int] | None) -> None:
    """Brings the passages (and, when on, their vectors) up to date in a separate session, so the caller's
    own unsaved changes are never committed by a lookup."""
    from app.ai.llm import LLMError
    from app.modules.places.models import Place

    with SessionLocal() as s:
        ids = place_ids
        if ids is None and city_ids is not None:
            ids = list(s.scalars(select(Place.id).where(Place.city_id.in_(city_ids))))
        sync(s, ids)
        if embeddings_on():
            stmt = select(KnowledgeChunk.id)
            if ids is not None:
                stmt = stmt.where(KnowledgeChunk.place_id.in_(ids))
            try:
                embed_missing(s, list(s.scalars(stmt)))
            except LLMError as exc:
                log.warning("could not embed passages, using keywords: %s", exc)
        s.commit()


def retrieve(
    db: Session,
    question: str,
    *,
    place_ids: list[int] | None = None,
    city_ids: list[int] | None = None,
    k: int = 4,
) -> Retrieval:
    """The k passages that best match the question, best first, limited to these places or cities."""
    refresh(place_ids, city_ids)
    stmt = select(KnowledgeChunk)
    if place_ids is not None:
        stmt = stmt.where(KnowledgeChunk.place_id.in_(place_ids))
    if city_ids is not None:
        stmt = stmt.where(KnowledgeChunk.city_id.in_(city_ids))
    chunks = list(db.scalars(stmt.order_by(KnowledgeChunk.place_id, KnowledgeChunk.position)))
    if not chunks or not question.strip():
        return Retrieval(hits=[], method="keywords")

    vectors = [c for c in chunks if c.embedding and c.embedding_model == settings.embedding_model]
    if embeddings_on() and len(vectors) == len(chunks):
        from app.ai.llm import LLMError, embed

        try:
            query = embed([question])[0]
            scored = sorted(((cosine(query, c.embedding), c) for c in chunks), key=lambda x: -x[0])
            hits = [Hit(c.place_id, c.text, round(s, 4)) for s, c in scored if s >= MIN_SIMILARITY][:k]
            return Retrieval(hits=hits, method="semantic")
        except LLMError as exc:
            log.warning("could not embed the question, using keywords: %s", exc)

    asked = keywords(question)
    scored = []
    for chunk in chunks:
        shared = len(asked & keywords(chunk.text))
        if shared:
            scored.append((shared / math.sqrt(len(asked) or 1), chunk))
    scored.sort(key=lambda x: (-x[0], x[1].place_id, x[1].position))
    return Retrieval(hits=[Hit(c.place_id, c.text, round(s, 4)) for s, c in scored[:k]], method="keywords")
