"""BE-009 and BE-008: the Paymob adapter against Paymob's published documentation, without a Paymob account.

The launch takes no real payments (owner decision, 2026-12-12), so these tests stand in for the sandbox run:
they check our requests and our reading of callbacks against the samples in Paymob's docs.
- HMAC: developers.paymob.com (Manage Callback → HMAC) and docs.oman.paymob.com/docs/hmac-calculation
- Refund: docs.paymob.com/docs/refund-transaction (POST /api/acceptance/void_refund/refund, Token secret key)
"""

import logging

import pytest

from app.modules.payments.providers import PAYMOB_HMAC_FIELDS, is_true, paymob_hmac_message
from tests.conftest import API
from tests.test_bookings import callback, confirmed, paymob, stay  # noqa: F401  pytest fixtures and helpers
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture

# Paymob's sample transaction processed callback (Oman docs), the fields that are signed
PAYMOB_SAMPLE = {
    "amount_cents": 100, "created_at": "2020-03-25T18:39:44.719228", "currency": "OMR", "error_occured": False,
    "has_parent_transaction": False, "id": 2556706, "integration_id": 6741, "is_3d_secure": True,
    "is_auth": False, "is_capture": False, "is_refunded": False, "is_standalone_payment": True,
    "is_voided": False, "order": {"id": 4778239, "merchant_order_id": None}, "owner": 4705, "pending": False,
    "source_data": {"pan": "2346", "sub_type": "MasterCard", "type": "card"}, "success": True,
}  # fmt: skip
# the string the same page says this callback gives
PAYMOB_SAMPLE_STRING = "1002020-03-25T18:39:44.719228OMRfalsefalse25567066741truefalsefalsefalsetruefalse47782394705false2346MasterCardcardtrue"  # noqa: E501


def test_hmac_message_matches_paymobs_own_sample():
    assert len(PAYMOB_HMAC_FIELDS) == 20
    assert paymob_hmac_message(PAYMOB_SAMPLE) == PAYMOB_SAMPLE_STRING


def test_hmac_message_matches_the_egypt_docs_sample_start():
    """developers.paymob.com shows the Egypt sample string starting like this (amount, date, currency, 2 flags)."""
    sample = {**PAYMOB_SAMPLE, "amount_cents": 100000, "created_at": "2024-06-13T11:33:44.592345", "currency": "EGP"}
    assert paymob_hmac_message(sample).startswith("1000002024-06-13T11:33:44.592345EGPfalsefalse")


@pytest.mark.parametrize(("value", "expected"), [(True, True), ("true", True), (False, False), ("false", False),
                                                  (None, False), ("yes", False)])  # fmt: skip
def test_paymob_booleans_as_json_or_text(value, expected):
    assert is_true(value) is expected


def start_paymob(client, stay, db):  # noqa: F811
    from app.modules.payments.models import Payment

    booking = confirmed(client, stay)
    start = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    return booking, start, db.get(Payment, start["id"]).provider_ref


def send(client, obj, signature):
    return client.post(f"{API}/payments/paymob/webhook?hmac={signature}", json={"type": "TRANSACTION", "obj": obj})


def test_intention_request_follows_the_docs(client, stay, paymob, db):  # noqa: F811
    _, start, ref = start_paymob(client, stay, db)
    url, headers, body = paymob[0]
    assert url.endswith("/v1/intention/") and headers["Authorization"] == "Token sk_test"
    assert body["amount"] == 600000 and body["currency"] == "EGP"  # in cents: 3 nights x 2 rooms x 1000 EGP
    assert body["payment_methods"] == [12345] and isinstance(body["payment_methods"][0], int)  # an int, per FAQ
    assert sum(i["amount"] * i["quantity"] for i in body["items"]) == body["amount"]  # items must add up
    assert body["special_reference"] == ref  # comes back as order.merchant_order_id
    assert body["notification_url"].endswith("/api/v1/payments/paymob/webhook")
    assert body["redirection_url"].endswith(f"/pay/{start['id']}")
    assert {"first_name", "last_name", "email", "phone_number", "country"} <= body["billing_data"].keys()


@pytest.mark.parametrize(
    "change",
    [{"amount_cents": 1000}, {"amount_cents": 600001}, {"currency": "USD"}, {"amount_cents": "abc"}],
)
def test_callback_with_another_amount_or_currency_changes_nothing(client, stay, paymob, db, caplog, change):  # noqa: F811
    """BE-008: a correctly signed callback for 10 EGP must not pay a 6,000 EGP booking."""
    from app.modules.payments.providers import paymob_signature

    booking, start, ref = start_paymob(client, stay, db)
    obj, _ = callback(ref)
    obj.update(change)
    with caplog.at_level(logging.WARNING, logger="egyptora.payments"):
        assert send(client, obj, paymob_signature(obj, "hmac_test")).status_code == 200
    payment = client.get(f"{API}/payments/{start['id']}", headers=stay["me"]).json()
    assert payment["status"] == "pending" and payment["booking_status"] == "confirmed"
    assert any("amount or currency differ" in r.getMessage() for r in caplog.records)
    assert stay["me"]["Authorization"] not in caplog.text  # nothing personal in the log line

    obj, signature = callback(ref)  # the right callback afterwards still pays it
    assert send(client, obj, signature).status_code == 200
    assert client.get(f"{API}/bookings/{booking['id']}", headers=stay["me"]).json()["status"] == "paid"


def test_text_booleans_are_read_as_paymob_means_them(client, stay, paymob, db):  # noqa: F811
    from app.modules.payments.providers import paymob_signature

    _, start, ref = start_paymob(client, stay, db)
    obj, _ = callback(ref)
    obj.update({"success": "true", "is_voided": "false", "is_refunded": "false", "pending": "false"})
    assert send(client, obj, paymob_signature(obj, "hmac_test")).status_code == 200
    assert client.get(f"{API}/payments/{start['id']}", headers=stay["me"]).json()["status"] == "succeeded"


def test_declined_callback_keeps_the_banks_reason(client, stay, paymob, db):  # noqa: F811
    _, start, ref = start_paymob(client, stay, db)
    obj, signature = callback(ref, success=False)
    obj["data"] = {"message": "Insufficient funds"}
    from app.modules.payments.providers import paymob_signature

    assert send(client, obj, paymob_signature(obj, "hmac_test")).status_code == 200
    declined = client.get(f"{API}/payments/{start['id']}", headers=stay["me"]).json()
    assert declined["status"] == "failed" and declined["failure_reason"] == "Insufficient funds"
