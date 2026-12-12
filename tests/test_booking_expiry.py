"""BL-002: 24 hours for the company to answer, 24 hours to pay, and no payment after the check-in day."""

from datetime import datetime, timedelta

import pytest

from app.core import clock, mailer
from app.modules.bookings import expiry
from tests.conftest import API
from tests.test_bookings import book, confirmed, stay  # noqa: F401  pytest fixture and helpers
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture

REAL_NOW = clock.now


@pytest.fixture
def later(monkeypatch):
    """later(hours=25) moves the business clock forward from now."""

    def move(**delta):
        moved = REAL_NOW() + timedelta(**delta)
        monkeypatch.setattr(clock, "now", lambda: moved)
        return moved

    return move


def status_of(client, stay, booking_id):  # noqa: F811
    return client.get(f"{API}/bookings/{booking_id}", headers=stay["me"]).json()


def test_unanswered_request_expires_after_24_hours(client, stay, later):  # noqa: F811
    booking = book(client, stay).json()
    assert booking["status"] == "pending"
    created = datetime.fromisoformat(booking["created_at"])
    assert datetime.fromisoformat(booking["expires_at"]) == created + timedelta(hours=24)
    later(hours=23)
    assert status_of(client, stay, booking["id"])["status"] == "pending"  # not yet
    mailer.outbox.clear()
    later(hours=24, minutes=1)
    seen = status_of(client, stay, booking["id"])
    assert seen["status"] == "expired" and seen["cancel_reason"] == expiry.NO_ANSWER
    assert seen["expires_at"] is None and not seen["can_pay"] and not seen["can_cancel"]
    assert {m.subject.split(":")[0] for m in mailer.outbox} == {"Booking expired", "Booking request expired"}
    res = client.post(f"{API}/company/bookings/{booking['id']}/confirm", headers=stay["seller"])
    assert res.status_code == 409  # too late to confirm


def test_the_company_cannot_confirm_late_even_before_a_sweep(client, stay, later, monkeypatch):  # noqa: F811
    booking = book(client, stay).json()
    later(hours=25)
    monkeypatch.setattr(expiry, "expire_overdue", lambda db: [])  # as if no sweep had run
    res = client.post(f"{API}/company/bookings/{booking['id']}/confirm", headers=stay["seller"])
    assert res.status_code == 409 and "expired" in res.json()["detail"]


def test_confirmed_booking_must_be_paid_within_24_hours(client, stay, later, monkeypatch):  # noqa: F811
    booking = confirmed(client, stay)
    assert datetime.fromisoformat(booking["expires_at"]) == datetime.fromisoformat(booking["confirmed_at"]) + timedelta(
        hours=24
    )
    later(hours=25)
    monkeypatch.setattr(expiry, "expire_overdue", lambda db: [])  # the pay route checks its own booking
    res = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"])
    assert res.status_code == 409 and expiry.NOT_PAID in res.json()["detail"]
    monkeypatch.undo()
    later(hours=25)
    assert status_of(client, stay, booking["id"])["status"] == "expired"


def test_a_same_day_booking_must_be_paid_by_the_end_of_that_day(client, stay):  # noqa: F811
    """The 24 hours to pay would run into tomorrow; the end of the check-in day (Cairo) comes first."""
    booking = confirmed(client, stay, check_in=clock.today().isoformat())
    due = datetime.fromisoformat(booking["expires_at"]).astimezone(clock.BUSINESS_TZ)
    assert (due.date(), due.hour, due.minute) == (clock.today() + timedelta(days=1), 0, 0)
    assert due <= datetime.fromisoformat(booking["confirmed_at"]) + timedelta(hours=24)


def test_paying_on_the_check_in_day_works(client, stay, monkeypatch):  # noqa: F811
    booking = confirmed(client, stay, check_in=clock.today().isoformat())
    res = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"])
    assert res.status_code == 201


def test_check_in_day_passed_expires_with_its_own_reason(client, stay, later):  # noqa: F811
    booking = confirmed(client, stay, check_in=clock.today().isoformat())
    later(days=1, hours=1)
    seen = status_of(client, stay, booking["id"])
    assert seen["status"] == "expired" and seen["cancel_reason"] == expiry.STAY_PASSED


def test_money_arriving_after_expiry_is_refunded(client, stay, later, db):  # noqa: F811
    from app.modules.payments.models import Payment
    from app.modules.payments.service import settle

    booking = confirmed(client, stay)
    payment_id = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()["id"]
    later(hours=25)
    assert status_of(client, stay, booking["id"])["status"] == "expired"
    assert settle(db, db.get(Payment, payment_id), True) == "refunded"  # the card went through after the deadline
    db.commit()


def test_paid_bookings_never_expire(client, stay, later):  # noqa: F811
    from tests.test_bookings import pay

    booking = confirmed(client, stay)
    pay(client, stay, booking["id"])
    later(days=60)
    assert status_of(client, stay, booking["id"])["status"] == "paid"


def test_the_scheduler_command_expires_and_reports(client, stay, later, capsys):  # noqa: F811
    from scripts import expire_bookings

    book(client, stay)
    later(hours=25)
    expire_bookings.main()
    assert "expired" in capsys.readouterr().out
    expire_bookings.main()  # running again finds nothing new
    assert capsys.readouterr().out.strip() == "expired 0 booking(s)"


def test_expired_is_a_filter_for_traveler_company_and_admin(client, stay, later, admin):  # noqa: F811
    book(client, stay)
    later(hours=25)
    assert len(client.get(f"{API}/bookings?status=expired", headers=stay["me"]).json()) == 1
    company = client.get(f"{API}/company/bookings?status=expired", headers=stay["seller"]).json()
    assert company["total"] >= 1
    assert client.get(f"{API}/admin/bookings?status=expired", headers=admin).status_code == 200
