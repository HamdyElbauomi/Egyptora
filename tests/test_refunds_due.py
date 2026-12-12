"""BE-010: money that arrives for a closed booking and can't be refunded automatically is listed for the admin."""

import logging

import pytest

from app.modules.payments import providers
from tests.conftest import API
from tests.test_bookings import confirmed, pay, stay  # noqa: F401  pytest fixture and helpers
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture


@pytest.fixture
def refunds_fail(monkeypatch):
    def refuse(self, payment):
        raise providers.PaymentError("provider down")

    monkeypatch.setattr(providers.FakeProvider, "refund", refuse)
    return monkeypatch


def paid_after_cancel(client, stay):  # noqa: F811
    """The traveler opened the payment page, cancelled in another tab, then the card went through."""
    booking = confirmed(client, stay)
    payment = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    client.post(f"{API}/bookings/{booking['id']}/cancel", json={}, headers=stay["me"])
    done = client.post(f"{API}/payments/{payment['id']}/fake-complete", json={"success": True}, headers=stay["me"])
    return booking["id"], payment["id"], done.json()


def due_ids(client, admin):  # noqa: F811
    return [r["payment_id"] for r in client.get(f"{API}/admin/payments/refunds-due", headers=admin).json()]


def overview_count(client, admin):  # noqa: F811
    return client.get(f"{API}/admin/stats", headers=admin).json()["needs_attention"]["refunds_due"]


def test_failed_automatic_refund_is_listed_and_logged(client, stay, admin, refunds_fail, caplog):  # noqa: F811
    before = overview_count(client, admin)
    with caplog.at_level(logging.ERROR, logger="egyptora.payments"):
        booking_id, payment_id, payment = paid_after_cancel(client, stay)
    assert payment["status"] == "succeeded" and payment["booking_status"] == "cancelled"  # money held, nothing booked
    assert any(r.levelno == logging.ERROR and "refund failed" in r.getMessage() for r in caplog.records)
    assert "@" not in caplog.text  # no email address in the log
    assert payment_id in due_ids(client, admin) and overview_count(client, admin) == before + 1
    row = next(
        r
        for r in client.get(f"{API}/admin/payments/refunds-due", headers=admin).json()
        if r["payment_id"] == payment_id
    )
    assert row["booking_id"] == booking_id and row["booking_status"] == "cancelled" and row["amount"] == 6000


def test_admin_retries_until_the_refund_goes_through(client, stay, admin, refunds_fail):  # noqa: F811
    _, payment_id, _ = paid_after_cancel(client, stay)
    again = client.post(f"{API}/admin/payments/{payment_id}/refund", headers=admin)
    assert again.status_code == 502 and payment_id in due_ids(client, admin)  # still down: still listed
    refunds_fail.undo()  # the provider works again
    done = client.post(f"{API}/admin/payments/{payment_id}/refund", headers=admin)
    assert done.status_code == 200 and done.json()["status"] == "refunded" and done.json()["failure_reason"] is None
    assert payment_id not in due_ids(client, admin)
    assert client.post(f"{API}/admin/payments/{payment_id}/refund", headers=admin).status_code == 409  # done once


def test_refund_route_rules(client, stay, admin):  # noqa: F811
    booking = confirmed(client, stay)
    paid = pay(client, stay, booking["id"])
    assert (
        client.post(f"{API}/admin/payments/{paid['id']}/refund", headers=admin).status_code == 409
    )  # a normal payment
    assert client.post(f"{API}/admin/payments/999999/refund", headers=admin).status_code == 404
    for who in (stay["me"], stay["seller"]):
        assert client.get(f"{API}/admin/payments/refunds-due", headers=who).status_code == 403
        assert client.post(f"{API}/admin/payments/{paid['id']}/refund", headers=who).status_code == 403


def test_a_working_automatic_refund_lists_nothing(client, stay, admin):  # noqa: F811
    _, payment_id, payment = paid_after_cancel(client, stay)
    assert payment["status"] == "refunded" and payment_id not in due_ids(client, admin)
