"""AI-002: a slow or failing model provider costs requests little time: short timeout, one retry for errors
that usually pass, and a circuit breaker that skips the model during an outage."""

import time

import httpx
import pytest

from app.ai import llm
from app.ai.place_qa import AskIn, ask
from app.core.config import settings
from tests.test_llm import NOTES, FakeModel


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(settings, "use_llm", True)
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", fake)
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: fake.sent.append({"slept": seconds}))
    return fake


def calls(fake):
    return [s for s in fake.sent if "slept" not in s]


def test_defaults_are_short():
    assert settings.llm_timeout_seconds <= 12 and settings.llm_retries == 1


def test_one_retry_for_errors_that_usually_pass(model):
    model.replies = [503, {"ok": True}]
    assert llm.complete_json("s", "u") == {"ok": True}
    assert len(calls(model)) == 2 and {"slept": 0.5} in model.sent

    model.replies = [httpx.ConnectError("refused"), {"ok": 2}]
    assert llm.complete_json("s", "u") == {"ok": 2}


def test_retry_after_is_honoured_but_capped(model, monkeypatch):
    def rate_limited(url, headers=None, json=None, timeout=None):  # noqa: A002
        model.sent.append(json)
        if len(calls(model)) == 1:
            return httpx.Response(429, headers={"retry-after": "30"}, json={})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": 1}'}}]})

    monkeypatch.setattr(llm.httpx, "post", rate_limited)
    assert llm.complete_json("s", "u") == {"ok": 1}
    assert {"slept": 2.0} in model.sent  # 30 s asked, 2 s waited


def test_timeouts_and_client_errors_are_not_retried(model):
    model.replies = [httpx.ReadTimeout("slow")]
    with pytest.raises(llm.LLMError, match="longer than"):
        llm.complete_json("s", "u")
    model.replies = [400]
    with pytest.raises(llm.LLMError, match="400"):
        llm.complete_json("s", "u")
    assert len(calls(model)) == 2


def test_outage_opens_the_breaker_and_answers_fall_back_at_once(model):
    """3 provider failures in a row: the model is skipped for 30 s and answers come from the rules immediately."""
    q = AskIn(question="How many columns?", place_name="Karnak", verified_info=NOTES)
    model.replies = [httpx.ReadTimeout("down")] * 3
    for _ in range(3):
        assert ask(q).grounded is True  # the sentence matcher answers each time
    sent_before = len(calls(model))
    started = time.perf_counter()
    for _ in range(20):
        assert ask(q).grounded is True
    assert len(calls(model)) == sent_before  # no network while open
    assert time.perf_counter() - started < 2  # AI-002 acceptance: fallback in < 2 s after the breaker opens


def test_after_the_pause_one_trial_call_decides(model, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(llm.time, "monotonic", lambda: now[0])
    model.replies = [500, 500, 500]
    monkeypatch.setattr(settings, "llm_retries", 0)
    for _ in range(3):
        with pytest.raises(llm.LLMError):
            llm.complete_json("s", "u")
    with pytest.raises(llm.LLMError, match="paused"):
        llm.complete_json("s", "u")

    now[0] += settings.llm_breaker_seconds + 1  # the pause is over: one trial
    model.replies = [500]
    with pytest.raises(llm.LLMError, match="500"):
        llm.complete_json("s", "u")
    with pytest.raises(llm.LLMError, match="paused"):  # it failed: paused again
        llm.complete_json("s", "u")

    now[0] += settings.llm_breaker_seconds + 1
    model.replies = [{"back": True}, {"again": True}]
    assert llm.complete_json("s", "u") == {"back": True}  # the trial worked: closed
    assert llm.complete_json("s", "u") == {"again": True}


def test_a_bad_reply_from_a_working_model_does_not_count(model):
    model.replies = ["not json at all"] * 5
    for _ in range(5):
        with pytest.raises(llm.LLMError, match="JSON"):
            llm.complete_json("s", "u")
    assert llm.breaker.failures == 0  # the provider works; the model's answer was the problem


def test_embeddings_share_the_breaker(model, monkeypatch):
    monkeypatch.setattr(settings, "llm_retries", 0)
    model.replies = [502, 502, 502]
    for _ in range(3):
        with pytest.raises(llm.LLMError):
            llm.embed(["a"])
    with pytest.raises(llm.LLMError, match="paused"):
        llm.complete_json("s", "u")
