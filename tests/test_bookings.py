"""Bookings and payments: request, company confirm/reject, pay (fake provider and Paymob callback), cancel, refund."""

from datetime import date, timedelta

import pytest

from app.core import clock, mailer
from app.core.config import settings
from app.modules.payments import providers
from app.modules.payments.providers import paymob_signature
from tests.conftest import API, auth_header
from tests.test_offers import PDF, company, hotel, offer  # noqa: F401  pytest fixtures and helper
from tests.test_trips import admin, uid  # noqa: F401  pytest fixtures

SOON = clock.today() + timedelta(days=20)


@pytest.fixture
def stay(client, hotel, company):
    """A live offer (1000 EGP, free cancellation up to 3 days before), its company and a traveler."""
    h = hotel(f"Book Hotel {uid()}")
    seller, company_id = company(f"Book Seller {uid()}")
    o = offer(client, seller, h["id"], 1000, free_cancellation=True, cancellation_days=3, board="breakfast")
    traveler = auth_header(client, f"booker-{uid()}@test.dev")
    return {"hotel": h, "seller": seller, "company_id": company_id, "offer": o, "me": traveler}


def book(client, stay, **extra):
    body = {"offer_id": stay["offer"]["id"], "check_in": SOON.isoformat(), "nights": 3, "rooms": 2,
            "guest_name": "Sara Ali", "guest_phone": "+20 100 123 4567", "accept_terms": True, **extra}  # fmt: skip
    return client.post(f"{API}/bookings", json=body, headers=stay["me"])


def confirmed(client, stay, **extra):
    booking = book(client, stay, **extra).json()
    res = client.post(f"{API}/company/bookings/{booking['id']}/confirm", headers=stay["seller"])
    assert res.status_code == 200, res.text
    return res.json()


def pay(client, stay, booking_id, success=True):
    payment = client.post(f"{API}/bookings/{booking_id}/pay", headers=stay["me"])
    assert payment.status_code == 201, payment.text
    done = client.post(
        f"{API}/payments/{payment.json()['id']}/fake-complete", json={"success": success}, headers=stay["me"]
    )
    assert done.status_code == 200, done.text
    return done.json()


def test_request_copies_price_and_policy(client, stay):
    mailer.outbox.clear()
    res = book(client, stay, note="Late arrival")
    assert res.status_code == 201, res.text
    b = res.json()
    assert b["status"] == "pending" and b["total_price"] == 1000 * 3 * 2
    assert b["check_out"] == (SOON + timedelta(days=3)).isoformat() and b["board"] == "breakfast"
    assert b["free_cancellation_until"] == (SOON - timedelta(days=3)).isoformat()
    assert b["can_pay"] is False and b["can_cancel"] is True
    assert {m.subject.split(":")[0] for m in mailer.outbox} >= {"New booking request"}

    # a later price change doesn't touch the booking
    client.patch(f"{API}/company/offers/{stay['offer']['id']}", json={"price_per_night": 5000}, headers=stay["seller"])
    assert client.get(f"{API}/bookings/{b['id']}", headers=stay["me"]).json()["total_price"] == 6000

    other = auth_header(client, f"nosy-{uid()}@test.dev")
    assert client.get(f"{API}/bookings/{b['id']}", headers=other).status_code == 404
    assert [x["id"] for x in client.get(f"{API}/bookings", headers=stay["me"]).json()] == [b["id"]]


def test_request_validation(client, stay):
    assert book(client, stay, check_in=(clock.today() - timedelta(days=1)).isoformat()).status_code == 400
    assert book(client, stay, nights=0).status_code == 422
    assert book(client, stay, trip_id=999999).status_code == 400
    assert client.post(f"{API}/company/offers/{stay['offer']['id']}/pause", headers=stay["seller"]).status_code == 200
    assert book(client, stay).status_code == 400  # paused offers can't be booked
    assert client.post(f"{API}/bookings", json={}, headers=stay["seller"]).status_code == 403  # companies can't book


def test_confirm_pay_and_company_view(client, stay):
    booking = book(client, stay).json()
    assert client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).status_code == 409  # not confirmed

    pending = client.get(f"{API}/company/bookings?status=pending", headers=stay["seller"]).json()
    assert [x["id"] for x in pending["data"]] == [booking["id"]]
    dash = client.get(f"{API}/company/dashboard", headers=stay["seller"]).json()
    assert dash["pending_bookings"] == 1 and dash["paid_bookings"] == 0

    res = client.post(f"{API}/company/bookings/{booking['id']}/confirm", headers=stay["seller"])
    assert res.status_code == 200 and res.json()["status"] == "confirmed" and res.json()["can_pay"]
    assert client.post(f"{API}/company/bookings/{booking['id']}/confirm", headers=stay["seller"]).status_code == 409

    start = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    assert start["provider"] == "fake" and start["checkout_url"].endswith(f"/pay/{start['id']}")
    assert start["amount"] == 6000 and start["status"] == "pending"

    declined = client.post(
        f"{API}/payments/{start['id']}/fake-complete", json={"success": False}, headers=stay["me"]
    ).json()
    assert declined["status"] == "failed" and declined["booking_status"] == "confirmed"

    mailer.outbox.clear()
    paid = pay(client, stay, booking["id"])
    assert paid["status"] == "succeeded" and paid["booking_status"] == "paid"
    assert any(m.subject.startswith("Paid, you're booked") for m in mailer.outbox)
    after = client.get(f"{API}/bookings/{booking['id']}", headers=stay["me"]).json()
    assert after["status"] == "paid" and [p["status"] for p in after["payments"]] == ["failed", "succeeded"]
    assert client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).status_code == 409  # already paid
    assert client.post(f"{API}/company/bookings/{booking['id']}/reject", json={"reason": "No"},
                       headers=stay["seller"]).status_code == 409  # fmt: skip

    dash = client.get(f"{API}/company/dashboard", headers=stay["seller"]).json()
    assert dash["paid_bookings"] == 1 and dash["paid_revenue"] == 6000


def test_reject_and_cancel_unpaid(client, stay, company):
    booking = book(client, stay).json()
    stranger, _ = company(f"Stranger Co {uid()}")
    assert client.post(f"{API}/company/bookings/{booking['id']}/confirm", headers=stranger).status_code == 404
    res = client.post(
        f"{API}/company/bookings/{booking['id']}/reject", json={"reason": "Fully booked"}, headers=stay["seller"]
    )
    assert res.status_code == 200 and res.json()["status"] == "rejected"
    assert res.json()["reject_reason"] == "Fully booked" and not res.json()["can_cancel"]

    second = confirmed(client, stay)
    res = client.post(f"{API}/bookings/{second['id']}/cancel", json={"reason": "Changed plans"}, headers=stay["me"])
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert client.post(f"{API}/bookings/{second['id']}/cancel", json={}, headers=stay["me"]).status_code == 409


def test_cancel_paid_refunds_until_the_deadline(client, stay, db):
    from app.modules.bookings.models import Booking

    booking = confirmed(client, stay)
    pay(client, stay, booking["id"])
    res = client.post(f"{API}/bookings/{booking['id']}/cancel", json={}, headers=stay["me"])
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert [p["status"] for p in res.json()["payments"]] == ["refunded"]

    late = confirmed(client, stay, check_in=(clock.today() + timedelta(days=2)).isoformat())
    pay(client, stay, late["id"])
    assert late["free_cancellation_until"] < clock.today().isoformat()
    assert client.post(f"{API}/bookings/{late['id']}/cancel", json={}, headers=stay["me"]).status_code == 409
    res = client.post(f"{API}/bookings/{late['id']}/cancel", json={"accept_no_refund": True}, headers=stay["me"])
    assert res.status_code == 200 and [p["status"] for p in res.json()["payments"]] == ["succeeded"]

    started = confirmed(client, stay)
    pay(client, stay, started["id"])
    row = db.get(Booking, started["id"])
    row.check_in = clock.today()
    db.commit()
    assert client.post(f"{API}/bookings/{started['id']}/cancel", json={"accept_no_refund": True},
                       headers=stay["me"]).status_code == 409  # fmt: skip


def test_admin_sees_bookings_and_stats(client, stay):
    booking = book(client, stay).json()
    admin = auth_header(client, "bookings-admin@test.dev", role="admin")
    page = client.get(f"{API}/admin/bookings?company_id={stay['company_id']}", headers=admin).json()
    assert [x["id"] for x in page["data"]] == [booking["id"]] and page["total"] == 1
    stats = client.get(f"{API}/admin/stats", headers=admin).json()
    assert stats["bookings"]["pending"] >= 1 and "stale_bookings" in stats["needs_attention"]


# ---------- Paymob ----------


@pytest.fixture
def paymob(monkeypatch):
    monkeypatch.setattr(settings, "payment_provider", "paymob")
    monkeypatch.setattr(settings, "paymob_secret_key", "sk_test")
    monkeypatch.setattr(settings, "paymob_public_key", "pk_test")
    monkeypatch.setattr(settings, "paymob_integration_id", 12345)
    monkeypatch.setattr(settings, "paymob_hmac_secret", "hmac_test")
    calls = []

    class FakeResponse:
        status_code = 201

        def __init__(self, body):
            self.body = body

        def json(self):
            return self.body

    def fake_post(url, headers, json, timeout):
        calls.append((url, headers, json))
        return FakeResponse({"client_secret": "cs_test_1"} if "intention" in url else {"success": True})

    monkeypatch.setattr(providers.httpx, "post", fake_post)
    return calls


def callback(payment_ref, success=True, txn_id=777):
    obj = {
        "id": txn_id, "pending": False, "success": success, "amount_cents": 600000, "currency": "EGP",
        "created_at": "2026-11-30T10:00:00", "error_occured": False, "has_parent_transaction": False,
        "integration_id": 12345, "is_3d_secure": True, "is_auth": False, "is_capture": False, "is_refunded": False,
        "is_standalone_payment": True, "is_voided": False, "owner": 1,
        "order": {"id": 99, "merchant_order_id": payment_ref},
        "source_data": {"pan": "2346", "sub_type": "MasterCard", "type": "card"},
    }  # fmt: skip
    return obj, paymob_signature(obj, "hmac_test")


def test_paymob_checkout_and_signed_callback(client, stay, paymob, db):
    from app.modules.payments.models import Payment

    booking = confirmed(client, stay)
    start = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    assert start["provider"] == "paymob"
    assert start["checkout_url"].endswith("unifiedcheckout/?publicKey=pk_test&clientSecret=cs_test_1")
    url, headers, body = paymob[0]
    assert url.endswith("/v1/intention/") and headers["Authorization"] == "Token sk_test"
    assert body["amount"] == 600000 and body["payment_methods"] == [12345]
    # with real payments on, the test card endpoint doesn't exist
    fake = client.post(f"{API}/payments/{start['id']}/fake-complete", json={"success": True}, headers=stay["me"])
    assert fake.status_code == 404

    ref = db.get(Payment, start["id"]).provider_ref
    obj, signature = callback(ref)
    hook = f"{API}/payments/paymob/webhook"
    assert client.post(f"{hook}?hmac=bad", json={"type": "TRANSACTION", "obj": obj}).status_code == 403
    assert client.post(f"{hook}?hmac={signature}", json={"type": "TRANSACTION", "obj": obj}).status_code == 200
    assert client.post(f"{hook}?hmac={signature}", json={"type": "TRANSACTION", "obj": obj}).status_code == 200
    paid = client.get(f"{API}/payments/{start['id']}", headers=stay["me"]).json()
    assert paid["status"] == "succeeded" and paid["booking_status"] == "paid"

    res = client.post(f"{API}/bookings/{booking['id']}/cancel", json={}, headers=stay["me"])
    assert res.status_code == 200 and res.json()["payments"][0]["status"] == "refunded"
    url, headers, body = paymob[-1]
    assert headers["Authorization"] == "Token sk_test"  # the refund uses the secret key too (Paymob docs)
    assert url.endswith("/api/acceptance/void_refund/refund") and body == {
        "transaction_id": 777,
        "amount_cents": 600000,
    }


def test_provider_is_the_one_named_never_a_fallback(paymob):
    assert providers.current_provider().name == "paymob"


def test_fake_payment_left_over_after_switching_to_paymob_cannot_be_completed(client, stay, monkeypatch):
    booking = confirmed(client, stay)
    start = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    assert start["provider"] == "fake"
    monkeypatch.setattr(settings, "payment_provider", "paymob")
    res = client.post(f"{API}/payments/{start['id']}/fake-complete", json={"success": True}, headers=stay["me"])
    assert res.status_code == 404
    assert client.get(f"{API}/bookings/{booking['id']}", headers=stay["me"]).json()["status"] == "confirmed"
