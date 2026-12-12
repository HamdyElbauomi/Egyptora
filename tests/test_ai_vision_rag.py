"""Monument recognition with a vision model, and retrieval (RAG) for place Q&A and the trip chat.
No real model is called: the vision answer and the embeddings are faked."""

import hashlib
import math
import re

import pytest

from app.ai import llm, recognizer
from app.ai.llm import LLMError
from app.ai.rag.index import reindex
from app.ai.rag.retrieve import retrieve
from app.ai.recognizer import Candidate, recognize
from app.core.config import settings
from tests.conftest import API
from tests.test_chat import say
from tests.test_trips import admin, generate, me, uid, world  # noqa: F401  pytest fixtures

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
CANDIDATES = [
    Candidate(label="philae_temple", name="Philae", city="Aswan"),
    Candidate(label="karnak_temple", name="Karnak"),
]


@pytest.fixture
def llm_on(monkeypatch):
    monkeypatch.setattr(settings, "use_llm", True)
    monkeypatch.setattr(settings, "llm_api_key", "test-key")


# ---------- recognition ----------


def test_vision_model_picks_a_known_monument(llm_on, monkeypatch):
    seen = {}

    def fake(system, user, **kw):
        seen["user"], seen["kw"] = user, kw
        return {"label": "philae_temple", "confidence": 1.4}

    monkeypatch.setattr(llm, "complete_json", fake)
    out = recognize(JPEG, CANDIDATES)
    assert out.label == "philae_temple" and out.confidence == 1.0  # clamped to 0..1
    text, image = seen["user"]
    assert "philae_temple" in text["text"] and image["image_url"]["url"].startswith("data:image/jpeg;base64,")


@pytest.mark.parametrize(
    "answer", [{"label": "eiffel_tower", "confidence": 0.99}, {"label": "philae_temple"}, LLMError("down")]
)
def test_vision_model_never_guesses(llm_on, monkeypatch, answer):
    def fake(*a, **kw):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(llm, "complete_json", fake)
    assert recognize(JPEG, CANDIDATES).label is None  # invented label, missing confidence, model down
    assert recognize(b"not an image", CANDIDATES).label is None


def test_mock_still_answers_without_a_model():
    assert recognize(b"egyptora-mock:luxor_temple:0.7", CANDIDATES).label == "luxor_temple"
    assert recognizer.mime_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"


# ---------- retrieval ----------


def fake_vector(text: str) -> list[float]:
    """A bag-of-words vector: texts sharing words point the same way (enough to test the plumbing)."""
    vec = [0.0] * 64
    for word in re.findall(r"[a-z؀-ۿ]+", text.lower()):
        vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1
    norm = math.sqrt(sum(v * v for v in vec)) or 1
    return [v / norm for v in vec]


@pytest.fixture
def temple(client, admin):
    tag = uid()
    city = client.post(f"{API}/admin/cities", json={"name": f"Rag City {tag}"}, headers=admin).json()["id"]
    body = {
        "city_id": city,
        "name": f"Rag Temple {tag}",
        "type": "monument",
        "verified_info": "The temple was built by Seti the First. It was buried by sand for centuries. "
        "Archaeologists cleared it in 1910.",
        "opening_hours": "8:00-17:00",
        "ticket_price": 200,
    }
    place = client.post(f"{API}/admin/places", json=body, headers=admin).json()
    return {"city": city, "place": place["id"], "tag": tag}


def test_passages_follow_the_place_text(client, admin, db, temple):
    hits = retrieve(db, "who built it", place_ids=[temple["place"]]).hits
    assert hits and "Seti" in hits[0].text and hits[0].text.startswith(f"Rag Temple {temple['tag']} (")
    facts = retrieve(db, "ticket price hours", place_ids=[temple["place"]]).hits
    assert "200 EGP" in facts[0].text

    client.patch(
        f"{API}/admin/places/{temple['place']}",
        json={"verified_info": "Built by Ramesses the Great."},
        headers=admin,
    )
    db.expire_all()
    texts = " ".join(h.text for h in retrieve(db, "who built it", place_ids=[temple["place"]]).hits)
    assert "Ramesses" in texts and "Seti" not in texts


def test_semantic_search_and_fallback(llm_on, monkeypatch, db, temple):
    calls = []

    def fake_embed(texts):
        calls.append(len(texts))
        return [fake_vector(t) for t in texts]

    monkeypatch.setattr(llm, "embed", fake_embed)
    reindex([temple["place"]])  # what saving the place does with embeddings on (AI-006)
    assert calls and sum(calls) >= 2  # its passages were embedded when indexed
    calls.clear()
    result = retrieve(db, "sand buried centuries", city_ids=[temple["city"]], k=2)
    assert result.method == "semantic" and "sand" in result.hits[0].text
    retrieve(db, "sand", city_ids=[temple["city"]])
    assert calls == [1, 1]  # answering embeds only the question, never passages

    def broken(texts):
        raise LLMError("down")

    monkeypatch.setattr(llm, "embed", broken)
    fallback = retrieve(db, "sand buried", city_ids=[temple["city"]])
    assert fallback.method == "keywords" and "sand" in fallback.hits[0].text


def test_place_question_uses_the_facts(client, me, temple):
    res = client.post(f"{API}/places/{temple['place']}/ask", json={"question": "Who built the temple?"}, headers=me)
    assert res.json()["grounded"] and "Seti" in res.json()["answer"]


def test_admin_rebuild_and_search(client, admin, temple):
    out = client.post(f"{API}/admin/ai/knowledge/rebuild", headers=admin).json()
    assert out["passages"] >= 2 and out["error"] is None
    found = client.get(f"{API}/admin/ai/knowledge/search", params={"q": "Seti", "city_id": temple["city"]},
                       headers=admin).json()  # fmt: skip
    assert found["method"] == "keywords" and found["passages"][0]["place_id"] == temple["place"]


def test_chat_answers_questions_only_from_verified_notes(client, me, admin, world):
    trip = generate(client, me, world)
    place = trip["itinerary"][0]["items"][0]
    client.patch(
        f"{API}/admin/places/{place['place_id']}",
        json={"verified_info": "It was carved for Queen Nefertari around 1250 BC."},
        headers=admin,
    )
    reply = say(client, me, trip["id"], f"Who carved {place['place_name']}?")
    assert reply["change"] is None and "Nefertari" in reply["content"]
    unknown = say(client, me, trip["id"], "Is there parking near the hotel?")
    assert unknown["change"] is None and "won't guess" in unknown["content"]


def test_answering_a_question_writes_nothing(db, temple):
    """AI-006: retrieval only reads. A place changed behind the admin routes' back keeps its old passages until
    it is saved through them (or scripts.build_knowledge runs)."""
    from sqlalchemy import func, select, text

    from app.ai.rag.models import KnowledgeChunk

    db.execute(text("UPDATE places SET verified_info = 'Changed directly.' WHERE id = :p"), {"p": temple["place"]})
    db.commit()
    before = db.execute(select(func.count(KnowledgeChunk.id), func.max(KnowledgeChunk.updated_at))).one()
    retrieve(db, "who built it", place_ids=[temple["place"]])
    retrieve(db, "anything", city_ids=[temple["city"]])
    assert db.execute(select(func.count(KnowledgeChunk.id), func.max(KnowledgeChunk.updated_at))).one() == before
    assert not db.new and not db.dirty
