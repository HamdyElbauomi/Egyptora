"""SEC-005: rate limits on sign-in and sign-up, per-user limits and daily quotas on AI features and writes."""

import time

import pytest
from sqlalchemy import text

from app.core import rate_limit
from app.core.config import settings
from app.core.database import engine
from app.core.rate_limit import LIMITS, Limit, count, hit
from tests.conftest import API, auth_header
from tests.test_scans import photo
from tests.test_trips import uid


@pytest.fixture
def limits_on(monkeypatch):
    """Turns limits on (conftest turns them off) with empty counters, so tests don't see each other's requests."""
    monkeypatch.setattr(settings, "rate_limits_enabled", True)
    # Windows are fixed (each hour starts a new one), so a test running across a boundary, as the suite did at
    # 00:00 UTC, would see its count restart. Hold the clock in the middle of a day-long window instead.
    middle = (time.time() // 86400) * 86400 + 43200
    monkeypatch.setattr(rate_limit.time, "time", lambda: middle)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM rate_limit_hits"))
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM rate_limit_hits"))


def small(monkeypatch, name: str, requests: int) -> None:
    old = LIMITS[name]
    monkeypatch.setitem(LIMITS, name, Limit(name, requests, old.seconds, old.by, old.message))


def login(client, email, password="wrong-password"):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


# ---------- sign-in and sign-up, per IP ----------


def test_sign_in_attempts_per_ip(client, limits_on, monkeypatch):
    small(monkeypatch, "login", 3)
    assert [login(client, f"ip-{i}@test.dev").status_code for i in range(3)] == [401, 401, 401]
    blocked = login(client, "ip-4@test.dev")
    assert blocked.status_code == 429
    assert 1 <= int(blocked.headers["retry-after"]) <= 60
    assert "Too many sign-in attempts" in blocked.json()["detail"]


def test_wrong_passwords_lock_the_account_not_the_others(client, limits_on, monkeypatch):
    monkeypatch.setattr(rate_limit, "LOGIN_FAILURES_PER_EMAIL", 3)
    email = f"locked-{uid()}@test.dev"
    auth_header(client, email)  # registers with password123
    assert [login(client, email).status_code for _ in range(3)] == [401, 401, 401]
    locked = login(client, email, "password123")  # even the right password waits now
    assert locked.status_code == 429 and "wrong passwords for this account" in locked.json()["detail"]
    other = f"free-{uid()}@test.dev"
    auth_header(client, other)
    assert login(client, other, "password123").status_code == 200


def test_sign_ups_per_ip(client, limits_on, monkeypatch):
    small(monkeypatch, "register", 2)
    body = {"name": "Many", "password": "password123", "accept_terms": True}
    codes = [
        client.post(f"{API}/auth/register", json={**body, "email": f"many-{uid()}@test.dev"}).status_code
        for _ in range(3)
    ]
    assert codes == [201, 201, 429]


# ---------- signed-in users ----------


def test_ai_search_is_limited_per_user(client, limits_on, monkeypatch):
    small(monkeypatch, "hotel-search", 2)
    me, other = auth_header(client, f"search-a-{uid()}@test.dev"), auth_header(client, f"search-b-{uid()}@test.dev")
    search = lambda h: client.post(f"{API}/hotels/search", json={"question": "cheap hotel"}, headers=h).status_code  # noqa: E731
    assert [search(me), search(me), search(me)] == [200, 200, 429]
    assert search(other) == 200  # someone else still can


def test_daily_quota_for_scans(client, limits_on, monkeypatch):
    small(monkeypatch, "scan-daily", 1)
    me = auth_header(client, f"scan-quota-{uid()}@test.dev")
    first = client.post(f"{API}/scans", files={"photo": photo("", 0.2)}, headers=me)
    second = client.post(f"{API}/scans", files={"photo": photo("", 0.2)}, headers=me)
    assert (first.status_code, second.status_code) == (201, 429)
    assert "today's photo limit" in second.json()["detail"]
    assert int(second.headers["retry-after"]) <= 86400


def test_unsigned_requests_are_refused_before_counting(client, limits_on):
    assert client.post(f"{API}/hotels/search", json={"question": "x"}).status_code == 401
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM rate_limit_hits")) == 0


def test_password_changes_are_limited(client, limits_on, monkeypatch):
    small(monkeypatch, "password-change", 1)
    me = auth_header(client, f"pw-{uid()}@test.dev")
    body = {"current_password": "password123", "new_password": "password456"}
    assert client.patch(f"{API}/me", json=body, headers=me).status_code == 200
    again = {"current_password": "password456", "new_password": "password789"}
    assert client.patch(f"{API}/me", json=again, headers=me).status_code == 429
    assert client.patch(f"{API}/me", json={"name": "Still fine"}, headers=me).status_code == 200


# ---------- the counters ----------


def test_windows_reset_and_keys_are_hashed(limits_on):
    key = rate_limit._key("unit", "198.51.100.7")
    start = 1_800_000_000  # the start of a 60-second window
    assert [hit(key, 60, now=start + 1), hit(key, 60, now=start + 59)] == [1, 2]
    assert hit(key, 60, now=start + 61) == 1  # next window starts again
    assert count(key, 60, now=start + 30) == 2
    with engine.connect() as conn:
        keys = conn.scalars(text("SELECT key FROM rate_limit_hits")).all()
    assert all(len(k) == 64 and "198.51" not in k for k in keys)


def test_off_means_nothing_is_counted(client, limits_on, monkeypatch):
    monkeypatch.setattr(settings, "rate_limits_enabled", False)
    for _ in range(3):
        login(client, "off@test.dev")
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM rate_limit_hits")) == 0


def test_every_limit_is_well_formed():
    for name, limit in LIMITS.items():
        assert limit.name == name and limit.requests > 0 and limit.seconds > 0 and limit.by in ("ip", "user")
