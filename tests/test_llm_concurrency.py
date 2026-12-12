"""PERF-002: only a few model calls wait on the network at once; the rest answer with the rules right away, and
no database connection is held while the model thinks."""

import threading
import time

import httpx
import pytest
from sqlalchemy import text

from app.ai import llm
from app.core.config import settings
from app.core.database import SessionLocal, engine, release_connection


def test_only_n_calls_wait_on_the_model(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "k")
    monkeypatch.setattr(settings, "llm_max_concurrent", 3)
    monkeypatch.setattr(settings, "llm_queue_seconds", 0.1)
    gate, inside, peak = threading.Event(), [0], [0]
    lock = threading.Lock()

    def slow_model(url, headers=None, json=None, timeout=None):  # noqa: A002
        with lock:
            inside[0] += 1
            peak[0] = max(peak[0], inside[0])
        gate.wait(5)
        with lock:
            inside[0] -= 1
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr(llm.httpx, "post", slow_model)
    results: list = []

    def call():
        started = time.perf_counter()
        try:
            results.append(("model", llm.complete_json("s", "u")))
        except llm.LLMError as exc:
            results.append(("busy", str(exc), time.perf_counter() - started))

    threads = [threading.Thread(target=call) for _ in range(10)]
    for t in threads:
        t.start()
    time.sleep(0.5)  # everyone has tried by now
    busy = [r for r in results if r[0] == "busy"]
    assert len(busy) == 7 and all("busy" in r[1] and r[2] < 0.5 for r in busy)  # turned away fast
    gate.set()
    for t in threads:
        t.join(5)
    assert peak[0] == 3 and sum(r[0] == "model" for r in results) == 3
    assert llm.breaker.failures == 0  # being busy is not the provider failing


def test_release_connection_hands_the_connection_back():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        before = engine.pool.checkedout()
        release_connection(db)
        assert engine.pool.checkedout() == before - 1


def test_release_connection_refuses_to_commit_unsaved_work():
    from app.modules.catalog.models import Interest

    with SessionLocal() as db:
        db.add(Interest(name="never saved"))
        with pytest.raises(RuntimeError):
            release_connection(db)
        db.rollback()
