"""PERF-003: list endpoints run the same number of queries whatever the number of rows."""

from contextlib import contextmanager

import pytest
from sqlalchemy import event

from app.core.database import engine
from tests.conftest import API
from tests.test_bookings import book, confirmed, pay, stay  # noqa: F401  pytest fixture and helpers
from tests.test_offers import company, hotel, offer  # noqa: F401  pytest fixtures and helper
from tests.test_trips import admin  # noqa: F401  pytest fixture


@contextmanager
def counting():
    seen: list[str] = []

    def count(conn, cursor, statement, *args):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", count)


def queries(client, url, headers=None):
    with counting() as seen:
        res = client.get(url, headers=headers)
    assert res.status_code == 200, res.text
    return len(seen)


def test_booking_lists(client, stay, admin):  # noqa: F811
    first = confirmed(client, stay)
    pay(client, stay, first["id"])
    urls = [(f"{API}/bookings", stay["me"]), (f"{API}/company/bookings", stay["seller"]),
            (f"{API}/admin/bookings", admin)]  # fmt: skip
    one = [queries(client, u, h) for u, h in urls]
    for n in range(2, 6):  # four more bookings, with payments
        b = confirmed(client, stay, nights=n)
        pay(client, stay, b["id"])
    assert [queries(client, u, h) for u, h in urls] == one


def test_landing_and_admin_stats(client, admin, company, hotel):  # noqa: F811
    landing_before = queries(client, f"{API}/landing")
    stats_before = queries(client, f"{API}/admin/stats", admin)
    h = hotel("Count Hotel")
    for i, price in enumerate((900, 1000, 1100, 300)):  # four more live offers, one suspiciously cheap
        seller, _ = company(f"Count Co {i}")
        offer(client, seller, h["id"], price)
    client.post(f"{API}/admin/ready-trips", json={"title": "Count trip", "days": 3, "budget_level": "mid",
                                                     "city_ids": [], "interest_ids": []}, headers=admin)  # fmt: skip
    assert queries(client, f"{API}/landing") == landing_before
    assert queries(client, f"{API}/admin/stats", admin) == stats_before


@pytest.mark.parametrize("path", ["/landing", "/admin/stats"])
def test_how_many(client, admin, path):  # noqa: F811
    """Recorded for the audit: the total per call, now independent of the data."""
    n = queries(client, f"{API}{path}", admin if path.startswith("/admin") else None)
    print(f"{path}: {n} queries")
    assert n <= 50
