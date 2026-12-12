"""PERF-001: public answers are cached for a minute per worker; admin and company changes clear them."""

import pytest
from sqlalchemy import text

from app.core import cache
from app.core.config import settings
from app.core.database import engine
from tests.conftest import API
from tests.test_trips import admin  # noqa: F401  pytest fixture


@pytest.fixture
def caching(monkeypatch):
    monkeypatch.setattr(settings, "public_cache_seconds", 60)
    cache.clear()
    yield
    cache.clear()


def rename_directly(interest_id, name):
    with engine.begin() as conn:  # behind the API's back, as another worker would
        conn.execute(text("UPDATE interests SET name = :n WHERE id = :i"), {"n": name, "i": interest_id})


def test_public_lists_are_cached_and_say_so(client, admin, caching):  # noqa: F811
    made = client.post(f"{API}/admin/interests", json={"name": "Cache Me"}, headers=admin).json()
    first = client.get(f"{API}/interests")
    assert first.headers["cache-control"] == "public, max-age=60"
    rename_directly(made["id"], "Changed Elsewhere")
    again = client.get(f"{API}/interests").json()
    assert any(i["name"] == "Cache Me" for i in again)  # still the cached copy
    for path in ("/cities", "/landing"):
        assert client.get(f"{API}{path}").headers["cache-control"] == "public, max-age=60"


def test_an_admin_change_clears_it_at_once(client, admin, caching):  # noqa: F811
    client.get(f"{API}/interests")
    made = client.post(f"{API}/admin/interests", json={"name": "Fresh Chip"}, headers=admin)
    assert made.status_code == 201
    assert any(i["name"] == "Fresh Chip" for i in client.get(f"{API}/interests").json())


def test_a_failed_or_read_only_request_keeps_it(client, admin, caching):  # noqa: F811
    made = client.post(f"{API}/admin/interests", json={"name": "Kept Chip"}, headers=admin).json()
    client.get(f"{API}/interests")
    rename_directly(made["id"], "Renamed Quietly")
    client.get(f"{API}/admin/stats", headers=admin)  # a read
    client.post(f"{API}/admin/interests", json={"name": ""}, headers=admin)  # a 422
    assert any(i["name"] == "Kept Chip" for i in client.get(f"{API}/interests").json())


def test_off_means_fresh_every_time(client, admin, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "public_cache_seconds", 0)
    made = client.post(f"{API}/admin/interests", json={"name": "Live Chip"}, headers=admin).json()
    rename_directly(made["id"], "Live Chip 2")
    assert any(i["name"] == "Live Chip 2" for i in client.get(f"{API}/interests").json())
    assert client.get(f"{API}/interests").headers["cache-control"] == "no-store"
