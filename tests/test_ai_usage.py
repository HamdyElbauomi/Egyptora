"""AI-001: every model call is counted per day and feature, a daily limit caps the site, and the admin sees it."""

import httpx
import pytest
from sqlalchemy import delete

from app.ai import llm, usage
from app.ai.place_qa import AskIn, ask
from app.core import clock
from app.core.config import settings
from app.core.database import SessionLocal
from tests.conftest import API
from tests.test_llm import NOTES, FakeModel
from tests.test_trips import admin  # noqa: F401  pytest fixture


@pytest.fixture
def model(monkeypatch):
    with SessionLocal() as db:  # today's counts start at zero for each test
        db.execute(delete(usage.AIUsage).where(usage.AIUsage.day == clock.today()))
        db.commit()
    fake = FakeModel()
    monkeypatch.setattr(settings, "use_llm", True)
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", fake)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    return fake


def today(feature):
    with SessionLocal() as db:
        return db.get(usage.AIUsage, (clock.today(), feature, settings.llm_model))


def test_calls_and_tokens_are_counted_per_feature(model, monkeypatch):
    def with_usage(url, headers=None, json=None, timeout=None):  # noqa: A002
        body = {"choices": [{"message": {"content": '{"answer": "134 columns.", "grounded": true}'}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 9}}  # fmt: skip
        return httpx.Response(200, json=body)

    monkeypatch.setattr(llm.httpx, "post", with_usage)
    q = AskIn(question="How many columns?", place_name="Karnak", verified_info=NOTES)
    ask(q)
    ask(q)
    row = today("qa")
    assert (row.calls, row.failures, row.skipped, row.prompt_tokens, row.completion_tokens) == (2, 0, 0, 240, 18)


def test_failures_and_skips_are_counted(model, monkeypatch):
    monkeypatch.setattr(settings, "llm_retries", 0)
    model.replies = [500, 500, 500]
    for _ in range(4):  # 3 failures open the breaker; the 4th is skipped
        with pytest.raises(llm.LLMError):
            llm.complete_json("s", "u", feature="chat")
    row = today("chat")
    assert (row.calls, row.failures, row.skipped) == (0, 3, 1)


def test_the_daily_limit_answers_with_the_rules(model, monkeypatch):
    monkeypatch.setattr(settings, "llm_daily_limit", 2)
    model.replies = [{"answer": "From the model.", "grounded": True}] * 5
    q = AskIn(question="How many columns?", place_name="Karnak", verified_info=NOTES)
    answers = [ask(q).answer for _ in range(4)]
    assert answers[:2] == ["From the model."] * 2
    assert all(a != "From the model." for a in answers[2:])  # the sentence matcher, from the notes
    assert len(model.sent) == 2  # the provider was asked twice, not four times
    row = today("qa")
    assert (row.calls, row.skipped) == (2, 2)


def test_no_limit_when_zero(model, monkeypatch):
    monkeypatch.setattr(settings, "llm_daily_limit", 0)
    model.replies = [{"ok": 1}] * 3
    for _ in range(3):
        llm.complete_json("s", "u")
    assert today("other").calls == 3


def test_counting_never_breaks_an_answer(model, monkeypatch):
    def broken_session():
        raise RuntimeError("database down")

    monkeypatch.setattr(usage, "SessionLocal", broken_session)
    monkeypatch.setattr(usage, "over_daily_limit", lambda: False)
    model.replies = [{"ok": True}]
    assert llm.complete_json("s", "u") == {"ok": True}


def test_admin_sees_usage_and_the_overview_warns(client, admin, model, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "llm_daily_limit", 10)
    model.replies = [{"ok": 1}] * 9
    for _ in range(9):
        llm.complete_json("s", "u", feature="search")
    out = client.get(f"{API}/admin/ai/usage", headers=admin).json()
    assert (out["daily_limit"], out["calls_today"]) == (10, 9)
    assert out["provider"] == "openrouter.ai" and out["chat_model"] == settings.llm_model
    row = next(r for r in out["days"] if r["feature"] == "search" and r["day"] == clock.today().isoformat())
    assert row["calls"] == 9
    attention = client.get(f"{API}/admin/stats", headers=admin).json()["needs_attention"]
    assert (attention["ai_calls_today"], attention["ai_daily_limit"]) == (9, 10)
    assert client.get(f"{API}/admin/ai/usage", headers=admin | {"Authorization": "Bearer x"}).status_code == 401


def test_answer_time_and_estimated_cost(client, admin, model, monkeypatch):  # noqa: F811
    """OBS-003: average answer time per row, and a cost estimate for models priced in LLM_PRICES."""

    def slow_with_usage(url, headers=None, json=None, timeout=None):  # noqa: A002
        clock_now[0] += 0.25  # each call "takes" 250 ms
        body = {"choices": [{"message": {"content": '{"ok": 1}'}}],
                "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 500_000}}  # fmt: skip
        return httpx.Response(200, json=body)

    clock_now = [100.0]
    monkeypatch.setattr(llm.time, "perf_counter", lambda: clock_now[0])
    monkeypatch.setattr(llm.httpx, "post", slow_with_usage)
    llm.complete_json("s", "u", feature="chat")
    llm.complete_json("s", "u", feature="chat")
    out = client.get(f"{API}/admin/ai/usage", headers=admin).json()
    row = next(r for r in out["days"] if r["feature"] == "chat" and r["day"] == clock.today().isoformat())
    assert row["avg_ms"] == 250 and row["cost_usd"] is None and out["cost_today_usd"] is None  # not priced

    monkeypatch.setattr(settings, "llm_prices", {settings.llm_model: (0.15, 0.6)})
    out = client.get(f"{API}/admin/ai/usage", headers=admin).json()
    row = next(r for r in out["days"] if r["feature"] == "chat" and r["day"] == clock.today().isoformat())
    assert row["cost_usd"] == 0.9  # 2M tokens in at 0.15, 1M out at 0.6
    assert out["cost_today_usd"] == out["cost_period_usd"] == row["cost_usd"]


def test_prices_come_from_a_json_setting(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("LLM_PRICES", '{"openai/gpt-4o-mini": [0.15, 0.6]}')
    assert Settings().llm_prices == {"openai/gpt-4o-mini": (0.15, 0.6)}
    assert usage.cost_usd("other/model", 10, 10) is None
