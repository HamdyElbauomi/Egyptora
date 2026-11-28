"""Feature A9 · Knowledge for the AI (admin): rebuild the retrieval index and try a question against it."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.rag.index import rebuild
from app.ai.rag.retrieve import retrieve
from app.core.database import get_db
from app.core.deps import require_role
from app.modules.accounts.models import User

router = APIRouter(prefix="/admin/ai/knowledge", tags=["A9 · Admin AI knowledge"])
admin = require_role("admin")


class RebuildOut(BaseModel):
    places_rebuilt: int = Field(description="Places whose passages were cut again because their text changed")
    passages: int
    embedded_now: int
    passages_with_vectors: int = Field(description="Passages that semantic search can use")
    error: str | None = Field(description="Why embedding stopped, if it did (search falls back to keywords)")


class PassageOut(BaseModel):
    place_id: int
    text: str
    score: float


class SearchOut(BaseModel):
    method: str = Field(description="semantic (embeddings) or keywords (fallback)")
    passages: list[PassageOut]


@router.post("/rebuild", response_model=RebuildOut)
def rebuild_index(user: User = Depends(admin), db: Session = Depends(get_db)) -> RebuildOut:
    """Why: after a bulk import of places, prepare every passage and vector now instead of on first question.
    (Passages also refresh by themselves when a place's verified info changes.)"""
    return RebuildOut(**rebuild(db))


@router.get("/search", response_model=SearchOut)
def search(
    q: str = Query(min_length=2, examples=["Who built Karnak?"]),
    city_id: int | None = None,
    k: int = Query(5, ge=1, le=20),
    user: User = Depends(admin),
    db: Session = Depends(get_db),
) -> SearchOut:
    """Why: check what the AI will read for a question (the passages place Q&A and the chat get)."""
    result = retrieve(db, q, city_ids=[city_id] if city_id else None, k=k)
    return SearchOut(
        method=result.method,
        passages=[PassageOut(place_id=h.place_id, text=h.text, score=h.score) for h in result.hits],
    )
