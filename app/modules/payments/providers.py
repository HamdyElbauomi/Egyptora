"""Payment providers. The app talks to one small interface, so another gateway can be added in one class.

- FakeProvider (PAYMENT_PROVIDER=fake, the default): no real money. The checkout link opens the app's test card
  page, which calls POST /payments/{id}/fake-complete. For development, tests and a DEMO_MODE site.
- PaymobProvider (PAYMENT_PROVIDER=paymob): Paymob's Intention API and Unified Checkout. The app refuses to
  start unless all PAYMOB_ keys are set (app/core/config.py), so there is no silent fallback. It follows
  Paymob's docs, but has only been tested against a mocked API, not a live Paymob account; try it with Paymob
  test keys before going live.
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import settings
from app.modules.accounts.models import User
from app.modules.bookings.models import Booking
from app.modules.payments.models import Payment


class PaymentError(Exception):
    pass


@dataclass
class Checkout:
    provider_ref: str
    checkout_url: str


class PaymentProvider(Protocol):
    name: str

    def start(self, payment: Payment, booking: Booking, user: User, hotel_name: str) -> Checkout: ...

    def refund(self, payment: Payment) -> None: ...


class FakeProvider:
    name = "fake"

    def start(self, payment: Payment, booking: Booking, user: User, hotel_name: str) -> Checkout:
        return Checkout(
            provider_ref=f"fake-{payment.id}-{secrets.token_hex(4)}",
            checkout_url=f"{settings.frontend_url.rstrip('/')}/pay/{payment.id}",
        )

    def refund(self, payment: Payment) -> None:
        return None


# Paymob signs its transaction callback with HMAC-SHA512 over these fields of `obj`, joined in this order.
PAYMOB_HMAC_FIELDS = (
    "amount_cents", "created_at", "currency", "error_occured", "has_parent_transaction", "id", "integration_id",
    "is_3d_secure", "is_auth", "is_capture", "is_refunded", "is_standalone_payment", "is_voided", "order.id",
    "owner", "pending", "source_data.pan", "source_data.sub_type", "source_data.type", "success",
)  # fmt: skip


def _field(obj: dict, path: str) -> str:
    value: object = obj
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    if isinstance(value, bool):
        return "true" if value else "false"
    return "" if value is None else str(value)


def paymob_signature(obj: dict, secret: str) -> str:
    message = "".join(_field(obj, f) for f in PAYMOB_HMAC_FIELDS)
    return hmac.new(secret.encode(), message.encode(), hashlib.sha512).hexdigest()


def paymob_signature_ok(obj: dict, received: str | None) -> bool:
    if not received or not settings.paymob_hmac_secret:
        return False
    return hmac.compare_digest(paymob_signature(obj, settings.paymob_hmac_secret), received.lower())


class PaymobProvider:
    name = "paymob"

    def _post(self, path: str, body: dict) -> dict:
        try:
            response = httpx.post(
                f"{settings.paymob_base_url.rstrip('/')}{path}",
                headers={"Authorization": f"Token {settings.paymob_secret_key}"},
                json=body,
                timeout=20,
            )
        except httpx.HTTPError as exc:
            raise PaymentError(f"could not reach Paymob: {exc.__class__.__name__}") from exc
        if response.status_code >= 300:
            raise PaymentError(f"Paymob answered {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise PaymentError("unexpected answer from Paymob") from exc

    def start(self, payment: Payment, booking: Booking, user: User, hotel_name: str) -> Checkout:
        ref = f"egyptora-{payment.id}-{secrets.token_hex(4)}"
        first, _, last = booking.guest_name.partition(" ")
        cents = payment.amount * 100
        data = self._post(
            "/v1/intention/",
            {
                "amount": cents,
                "currency": payment.currency,
                "payment_methods": [settings.paymob_integration_id],
                "items": [
                    {
                        "name": f"{hotel_name}, {booking.nights} night(s)"[:50],
                        "amount": cents,
                        "description": f"Booking #{booking.id}, {booking.room_type}",
                        "quantity": 1,
                    }
                ],
                "billing_data": {
                    "first_name": first or "Guest",
                    "last_name": last or "Guest",
                    "email": user.email,
                    "phone_number": booking.guest_phone,
                    **dict.fromkeys(("apartment", "floor", "street", "building", "city", "state"), "NA"),
                    "country": "EG",
                },
                "special_reference": ref,
                "notification_url": f"{settings.public_api_url.rstrip('/')}/api/v1/payments/paymob/webhook",
                "redirection_url": f"{settings.frontend_url.rstrip('/')}/pay/{payment.id}",
            },
        )
        client_secret = data.get("client_secret")
        if not client_secret:
            raise PaymentError("Paymob did not return a client secret")
        url = (
            f"{settings.paymob_base_url.rstrip('/')}/unifiedcheckout/"
            f"?publicKey={settings.paymob_public_key}&clientSecret={client_secret}"
        )
        return Checkout(provider_ref=ref, checkout_url=url)

    def refund(self, payment: Payment) -> None:
        if not payment.provider_txn_id:
            raise PaymentError("this payment has no Paymob transaction id to refund")
        self._post(
            "/api/acceptance/void_refund/refund",
            {"transaction_id": payment.provider_txn_id, "amount_cents": payment.amount * 100},
        )


def provider_named(name: str) -> PaymentProvider:
    return PaymobProvider() if name == "paymob" else FakeProvider()


def current_provider() -> PaymentProvider:
    """The provider PAYMENT_PROVIDER names. Startup checks guarantee Paymob has its keys when chosen."""
    return PaymobProvider() if settings.payment_provider == "paymob" else FakeProvider()
