"""BL-003: the company and the admin can cancel a paid booking, with a reason, and the traveler gets everything back."""

from datetime import timedelta

from app.core import clock, mailer
from app.modules.payments import providers
from tests.conftest import API
from tests.test_bookings import book, confirmed, pay, stay  # noqa: F401  pytest fixture and helpers
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture

REASON = {"reason": "The hotel closed for repairs on these dates"}


def paid_booking(client, stay, **extra):  # noqa: F811
    booking = confirmed(client, stay, **extra)
    pay(client, stay, booking["id"])
    return booking


def test_company_cancels_a_paid_booking_and_the_traveler_is_refunded(client, stay):  # noqa: F811
    # free cancellation is over (check-in in 2 days, 3 needed): the traveler gets no refund, but the company must
    booking = paid_booking(client, stay, check_in=(clock.today() + timedelta(days=2)).isoformat())
    mailer.outbox.clear()
    res = client.post(f"{API}/company/bookings/{booking['id']}/cancel", json=REASON, headers=stay["seller"])
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["status"] == "cancelled" and out["cancelled_by"] == "company"
    assert out["cancel_reason"] == REASON["reason"] and [p["status"] for p in out["payments"]] == ["refunded"]
    emails = [m for m in mailer.outbox if "cancelled your booking" in m.subject]
    assert len(emails) == 1 and REASON["reason"] in emails[0].body and "refunded in full" in emails[0].body


def test_company_rules(client, stay, db):  # noqa: F811
    from app.modules.bookings.models import Booking

    pending = book(client, stay).json()
    res = client.post(f"{API}/company/bookings/{pending['id']}/cancel", json=REASON, headers=stay["seller"])
    assert res.status_code == 409 and "reject" in res.json()["detail"]  # unpaid: reject is the way
    short = client.post(f"{API}/company/bookings/{pending['id']}/cancel", json={"reason": "no"}, headers=stay["seller"])
    assert short.status_code == 422  # a real reason is required

    ended = paid_booking(client, stay)
    row = db.get(Booking, ended["id"])
    row.check_in = clock.today() - timedelta(days=5)  # a 3-night stay that ended 2 days ago
    db.commit()
    res = client.post(f"{API}/company/bookings/{ended['id']}/cancel", json=REASON, headers=stay["seller"])
    assert res.status_code == 409 and "ended" in res.json()["detail"]


def test_another_company_cannot_cancel_it(client, stay, company):  # noqa: F811
    booking = paid_booking(client, stay)
    other, _ = company(f"Other Seller {booking['id']}")
    res = client.post(f"{API}/company/bookings/{booking['id']}/cancel", json=REASON, headers=other)
    assert res.status_code == 404


def test_admin_cancels_any_open_or_paid_booking(client, stay, admin):  # noqa: F811
    paid = paid_booking(client, stay)
    mailer.outbox.clear()
    res = client.post(f"{API}/admin/bookings/{paid['id']}/cancel", json=REASON, headers=admin)
    assert res.status_code == 200 and res.json()["cancelled_by"] == "admin"
    assert [p["status"] for p in res.json()["payments"]] == ["refunded"]
    subjects = {m.subject.split(":")[0] for m in mailer.outbox}
    assert subjects == {"The Egyptora team cancelled your booking", "Egyptora cancelled a booking"}  # traveler, company

    pending = book(client, stay, nights=2).json()
    res = client.post(f"{API}/admin/bookings/{pending['id']}/cancel", json=REASON, headers=admin)
    assert res.status_code == 200 and res.json()["payments"] == []
    assert client.post(f"{API}/admin/bookings/{pending['id']}/cancel", json=REASON, headers=admin).status_code == 409
    assert client.post(f"{API}/admin/bookings/999999/cancel", json=REASON, headers=admin).status_code == 404


def test_only_admins_use_the_admin_route(client, stay):  # noqa: F811
    booking = paid_booking(client, stay)
    for who in (stay["me"], stay["seller"]):
        assert client.post(f"{API}/admin/bookings/{booking['id']}/cancel", json=REASON, headers=who).status_code == 403


def test_a_refused_refund_changes_nothing(client, stay, monkeypatch):  # noqa: F811
    booking = paid_booking(client, stay)

    def refuse(self, payment):
        raise providers.PaymentError("provider down")

    monkeypatch.setattr(providers.FakeProvider, "refund", refuse)
    res = client.post(f"{API}/company/bookings/{booking['id']}/cancel", json=REASON, headers=stay["seller"])
    assert res.status_code == 502
    assert client.get(f"{API}/bookings/{booking['id']}", headers=stay["me"]).json()["status"] == "paid"


def test_every_ended_booking_says_who_ended_it(client, stay):  # noqa: F811
    cancelled = book(client, stay).json()
    client.post(f"{API}/bookings/{cancelled['id']}/cancel", json={}, headers=stay["me"])
    rejected = book(client, stay, nights=2).json()
    client.post(f"{API}/company/bookings/{rejected['id']}/reject", json={"reason": "Full"}, headers=stay["seller"])
    mine = {b["id"]: b["cancelled_by"] for b in client.get(f"{API}/bookings", headers=stay["me"]).json()}
    assert (mine[cancelled["id"]], mine[rejected["id"]]) == ("traveler", "company")
