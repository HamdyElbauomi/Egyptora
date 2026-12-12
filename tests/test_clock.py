"""BL-005: business dates follow Cairo, not the server's UTC clock."""

from datetime import UTC, date, datetime

import pytest

from app.core import clock
from tests.test_bookings import book, stay  # noqa: F401  pytest fixture and helper
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture


def cairo_at(utc: datetime):
    return lambda: utc.astimezone(clock.BUSINESS_TZ)


@pytest.mark.parametrize(
    ("utc", "cairo_day"),
    [
        (datetime(2026, 12, 12, 21, 59, tzinfo=UTC), date(2026, 12, 12)),  # 23:59 in Cairo (winter, UTC+2)
        (datetime(2026, 12, 12, 22, 30, tzinfo=UTC), date(2026, 12, 13)),  # 00:30 in Cairo, still the 12th in UTC
        (datetime(2026, 7, 1, 21, 30, tzinfo=UTC), date(2026, 7, 2)),  # 00:30 in Cairo (summer time, UTC+3)
    ],
)
def test_today_is_the_cairo_date(monkeypatch, utc, cairo_day):
    monkeypatch.setattr(clock, "now", cairo_at(utc))
    assert clock.today() == cairo_day


def test_booking_rules_use_the_cairo_date(client, stay, monkeypatch):  # noqa: F811
    """00:30 in Cairo on the 13th is 22:30 UTC on the 12th: a check-in on the 12th is already in the past."""
    monkeypatch.setattr(clock, "now", cairo_at(datetime(2026, 12, 12, 22, 30, tzinfo=UTC)))
    res = book(client, stay, check_in="2026-12-12")
    assert res.status_code == 400 and "past" in res.json()["detail"]
    assert book(client, stay, check_in="2026-12-13").status_code == 201
