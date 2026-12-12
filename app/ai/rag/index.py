"""Keeps knowledge_chunks in step with the places table, and fills in embeddings.

AI-006: the index changes only when places change: the admin's place routes call reindex() after saving,
`python -m scripts.seed` builds the passages, and `python -m scripts.build_knowledge` rebuilds everything and
adds missing vectors. Answering a question only reads (app/ai/rag/retrieve.py).

A place's document is its verified info plus its practical facts (hours, ticket, era). It is cut into
passages of a few sentences, each starting with "<Place> (<City>):" so a passage makes sense on its own.
"""

import hashlib
import logging
import re

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.ai.rag.models import KnowledgeChunk
from app.core.config import settings

log = logging.getLogger("egyptora.rag")

CHUNK_CHARS = 500  # a passage is cut after the sentence that passes this length
CHUNKER_VERSION = "1"  # bump to rebuild every passage after changing how text is cut
EMBED_BATCH = 32


def place_document(place, city_name: str) -> tuple[str, list[str]]:
    """(hash of the source text, passages). No passages when the place has nothing verified to say."""
    facts = []
    if place.opening_hours:
        facts.append(f"Opening hours: {place.opening_hours}.")
    if place.ticket_price is not None:
        facts.append(f"Ticket: {place.ticket_price} EGP." if place.ticket_price else "Entry is free.")
    if place.era:
        facts.append(f"Era: {place.era}.")
    if place.visit_minutes:
        facts.append(f"A visit takes about {place.visit_minutes} minutes.")
    info = (place.verified_info or "").strip()
    source = "\n".join([CHUNKER_VERSION, place.name, city_name, info, *facts])
    digest = hashlib.sha256(source.encode()).hexdigest()

    sentences = [s.strip() for s in re.split(r"(?<=[.!?؟])\s+", info) if s.strip()]
    passages, current = [], ""
    for sentence in sentences:
        current = f"{current} {sentence}".strip()
        if len(current) >= CHUNK_CHARS:
            passages.append(current)
            current = ""
    if current:
        passages.append(current)
    if facts:
        passages.append(" ".join(facts))
    if not info:
        return digest, []  # hours and tickets alone don't make a verified description
    prefix = f"{place.name} ({city_name}): "
    return digest, [prefix + p for p in passages]


def sync(db: Session, place_ids: list[int] | None = None) -> int:
    """Rebuilds the passages of places whose text changed (all places when place_ids is None).
    Returns how many places were rebuilt. Doesn't commit."""
    from app.modules.catalog.models import City
    from app.modules.places.models import Place

    stmt = select(Place, City.name).join(City, City.id == Place.city_id)
    if place_ids is not None:
        stmt = stmt.where(Place.id.in_(place_ids))
    stored_stmt = select(KnowledgeChunk.place_id, KnowledgeChunk.source_hash)
    if place_ids is not None:
        stored_stmt = stored_stmt.where(KnowledgeChunk.place_id.in_(place_ids))
    stored = dict(db.execute(stored_stmt).all())
    rebuilt = 0
    for place, city_name in db.execute(stmt).all():
        digest, passages = place_document(place, city_name)
        if stored.get(place.id) == digest or (not passages and place.id not in stored):
            continue
        db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.place_id == place.id))
        for i, text in enumerate(passages):
            db.add(KnowledgeChunk(place_id=place.id, city_id=place.city_id, position=i, text=text, source_hash=digest))
        rebuilt += 1
    db.flush()
    return rebuilt


def embeddings_on() -> bool:
    return settings.use_embeddings and settings.llm_ready


def embed_missing(db: Session, chunk_ids: list[int] | None = None) -> int:
    """Embeds passages that have no vector yet (or one from another model). Returns how many were embedded.
    Raises LLMError when the embedding API fails; vectors already stored stay. Doesn't commit."""
    from app.ai.llm import embed

    stmt = select(KnowledgeChunk).where(
        or_(KnowledgeChunk.embedding.is_(None), KnowledgeChunk.embedding_model != settings.embedding_model)
    )
    if chunk_ids is not None:
        stmt = stmt.where(KnowledgeChunk.id.in_(chunk_ids))
    todo = list(db.scalars(stmt.order_by(KnowledgeChunk.id)))
    done = 0
    for start in range(0, len(todo), EMBED_BATCH):
        batch = todo[start : start + EMBED_BATCH]
        vectors = embed([c.text for c in batch])
        for chunk, vector in zip(batch, vectors, strict=True):
            chunk.embedding, chunk.embedding_model = vector, settings.embedding_model
        db.flush()
        done += len(batch)
    return done


def rebuild(db: Session, *, embed: bool = True) -> dict:
    """Syncs every place and (when embeddings are on) embeds what's missing. Commits."""
    from app.ai.llm import LLMError

    rebuilt = sync(db)
    embedded, error = 0, None
    if embed and embeddings_on():
        try:
            embedded = embed_missing(db)
        except LLMError as exc:
            error = str(exc)
            log.warning("embedding failed during rebuild: %s", exc)
    db.commit()
    total = db.scalar(select(func.count(KnowledgeChunk.id))) or 0
    with_vectors = (
        db.scalar(
            select(func.count(KnowledgeChunk.id)).where(KnowledgeChunk.embedding_model == settings.embedding_model)
        )
        or 0
    )
    return {
        "places_rebuilt": rebuilt,
        "passages": total,
        "embedded_now": embedded,
        "passages_with_vectors": with_vectors,
        "error": error,
    }


def reindex(place_ids: list[int]) -> None:
    """Brings these places' passages (and, when on, their vectors) up to date, in a session of its own.
    AI-006: called after a place is saved (as a background task, so the admin doesn't wait for the embedding
    API), never while answering a question."""
    from app.ai.llm import LLMError
    from app.core.database import SessionLocal

    with SessionLocal() as s:
        sync(s, place_ids)
        if embeddings_on():
            ids = list(s.scalars(select(KnowledgeChunk.id).where(KnowledgeChunk.place_id.in_(place_ids))))
            try:
                embed_missing(s, ids)
            except LLMError as exc:
                log.warning("could not embed passages, retrieval matches words until the next save: %s", exc)
        s.commit()
