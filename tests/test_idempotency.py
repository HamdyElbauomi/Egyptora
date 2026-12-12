"""BE-004: a double click or a retry doesn't create a second booking or a second payment."""

import threading
from datetime import timedelta

from app.core import clock
from app.modules.payments.models import Payment
from tests.conftest import API
from tests.test_bookings import book, confirmed, paymob, stay  # noqa: F401  pytest fixtures and helpers
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture


def test_the_same_booking_request_twice_returns_the_first(client, stay):  # noqa: F811
    first = book(client, stay)
    again = book(client, stay)
    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json()["id"] == first.json()["id"]
    assert len(client.get(f"{API}/bookings", headers=stay["me"]).json()) == 1


def test_a_different_stay_or_a_closed_request_is_a_new_booking(client, stay):  # noqa: F811
    first = book(client, stay).json()
    later = (clock.today() + timedelta(days=25)).isoformat()
    assert book(client, stay, check_in=later).status_code == 201  # other dates
    assert book(client, stay, rooms=1).status_code == 201  # other number of rooms
    client.post(f"{API}/bookings/{first['id']}/cancel", json={}, headers=stay["me"])
    assert book(client, stay).status_code == 201  # the first one is cancelled: asking again is a new request


def test_two_copies_sent_at_the_same_moment_make_one_booking(client, stay):  # noqa: F811
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(book(client, stay).status_code)) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)
    assert sorted(codes) == [200, 200, 200, 200, 201]
    assert len(client.get(f"{API}/bookings", headers=stay["me"]).json()) == 1


def test_pressing_pay_twice_returns_the_same_payment(client, stay):  # noqa: F811
    booking = confirmed(client, stay)
    first = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"])
    again = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"])
    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json()["id"] == first.json()["id"] and again.json()["checkout_url"] == first.json()["checkout_url"]


def test_pressing_pay_twice_with_paymob_creates_one_checkout(client, stay, paymob):  # noqa: F811
    booking = confirmed(client, stay)
    ids = {client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()["id"] for _ in range(3)}
    assert len(ids) == 1
    assert sum("intention" in url for url, _, _ in paymob) == 1  # one call to Paymob, not three


def test_an_old_or_declined_attempt_is_not_reused(client, stay, db):  # noqa: F811
    booking = confirmed(client, stay)
    first = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    client.post(f"{API}/payments/{first['id']}/fake-complete", json={"success": False}, headers=stay["me"])
    retry = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"])
    assert retry.status_code == 201 and retry.json()["id"] != first["id"]  # declined: a fresh attempt

    row = db.get(Payment, retry.json()["id"])
    row.created_at = row.created_at - timedelta(minutes=31)  # its checkout link may have expired
    db.commit()
    newer = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"])
    assert newer.status_code == 201 and newer.json()["id"] != retry.json()["id"]
