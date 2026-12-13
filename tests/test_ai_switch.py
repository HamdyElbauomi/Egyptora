"""PRIV-003: a traveler who turns the AI off sends nothing to the model provider; features answer with their rules."""

from app.ai import llm
from tests.conftest import API, auth_header
from tests.test_ai_usage import model  # noqa: F401  (fixture: a fake model, usage counting at zero)
from tests.test_ai_vision_rag import temple  # noqa: F401  (fixture)
from tests.test_trips import admin, me, uid  # noqa: F401  (fixtures)


def ask(client, headers, place_id):
    return client.post(f"{API}/places/{place_id}/ask", json={"question": "Who built the temple?"}, headers=headers)


def test_turning_the_ai_off_keeps_my_questions_away_from_the_model(client, me, temple, model):  # noqa: F811
    model.replies = [{"answer": "Seti the First built it.", "grounded": True}] * 3
    assert client.get(f"{API}/me", headers=me).json()["ai_enabled"] is True
    assert ask(client, me, temple["place"]).status_code == 200
    asked = len(model.sent)
    assert asked >= 1  # with the AI on, the question reaches the model

    res = client.patch(f"{API}/me", json={"ai_enabled": False}, headers=me)
    assert res.status_code == 200 and res.json()["ai_enabled"] is False
    answer = ask(client, me, temple["place"])
    assert answer.status_code == 200 and "Seti" in answer.json()["answer"]  # the rules answer from the notes
    assert len(model.sent) == asked  # nothing sent

    client.patch(f"{API}/me", json={"ai_enabled": True}, headers=me)
    ask(client, me, temple["place"])
    assert len(model.sent) > asked


def test_the_switch_is_per_request_and_per_user(client, me, temple, model):  # noqa: F811
    client.patch(f"{API}/me", json={"ai_enabled": False}, headers=me)
    model.replies = [{"answer": "Seti the First built it.", "grounded": True}] * 2
    ask(client, me, temple["place"])
    assert model.sent == []
    someone_else = auth_header(client, f"ai-on-{uid()}@test.dev")
    other = ask(client, someone_else, temple["place"])  # another account, the next request: the model is used
    assert other.status_code == 200, other.text
    assert len(model.sent) == 1
    assert llm.ai_turned_off() is False  # outside a request: on
