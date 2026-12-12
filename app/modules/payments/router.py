"""Feature T14 · Pay for a confirmed booking."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_role
from app.modules.accounts.models import User
from app.modules.bookings.models import Booking
from app.modules.bookings.service import get_own_booking, notify
from app.modules.payments.models import Payment
from app.modules.payments.providers import is_true, paymob_signature_ok
from app.modules.payments.schemas import FakeCompleteIn, PaymentOut
from app.modules.payments.service import settle, start_payment, to_payment_out

router = APIRouter(tags=["T14 · Payments"])
traveler = require_role("traveler")
log = logging.getLogger("egyptora.payments")


def get_own_payment(db: Session, user: User, payment_id: int) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None or payment.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Payment {payment_id} not found")
    return payment


def after_settle(db: Session, payment: Payment, outcome: str) -> None:
    db.commit()
    if outcome == "paid":
        booking = db.get(Booking, payment.booking_id)
        if booking is not None:
            notify(db, booking, "paid")


@router.post(
    "/bookings/{booking_id}/pay",
    response_model=PaymentOut,
    status_code=201,
    responses={200: {"model": PaymentOut, "description": "A payment started in the last 30 minutes: that one"}},
)
def pay(
    booking_id: int, response: Response, user: User = Depends(traveler), db: Session = Depends(get_db)
) -> PaymentOut:
    """Why: the company confirmed; the traveler pays the booking's total_price. 409 unless the booking is confirmed.
    Returns checkout_url: send the traveler there. With the fake provider (the default) it is the app's test
    card page (/pay/{payment_id}); with Paymob it is Paymob's checkout, which comes back to the same page.
    Then: GET /payments/{id} shows the result; the booking turns "paid" when the payment succeeds.
    Pressing Pay again within 30 minutes returns the same pending payment (200) instead of a second one."""
    payment, new = start_payment(db, user, get_own_booking(db, user, booking_id, lock=True))
    db.commit()
    if not new:
        response.status_code = 200
    return to_payment_out(db, payment)


@router.get("/payments/{payment_id}", response_model=PaymentOut)
def payment_status(payment_id: int, user: User = Depends(traveler), db: Session = Depends(get_db)) -> PaymentOut:
    """Why: the page the traveler comes back to after paying checks how it went (pending, succeeded, failed)."""
    return to_payment_out(db, get_own_payment(db, user, payment_id))


@router.post("/payments/{payment_id}/fake-complete", response_model=PaymentOut)
def fake_complete(
    payment_id: int, body: FakeCompleteIn, user: User = Depends(traveler), db: Session = Depends(get_db)
) -> PaymentOut:
    """Why: the test card page finishes a fake payment: success=true pays the booking, false declines.
    404 unless PAYMENT_PROVIDER=fake, so a site taking real money has no such endpoint. Only for payments
    made with the fake provider (409 otherwise), so it can't mark a real payment as paid."""
    if settings.payment_provider != "fake":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    payment = get_own_payment(db, user, payment_id)
    if payment.provider != "fake":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only test payments can be completed here")
    outcome = settle(db, payment, body.success, reason=None if body.success else "Test card declined")
    after_settle(db, payment, outcome)
    return to_payment_out(db, payment)


def amount_matches(obj: dict, payment: Payment) -> bool:
    try:
        cents = int(obj.get("amount_cents"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    return cents == payment.amount * 100 and str(obj.get("currency") or "").upper() == payment.currency


@router.post("/payments/paymob/webhook", status_code=200, include_in_schema=True)
async def paymob_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    """Why: Paymob tells us how a payment went (its "transaction processed callback").
    The HMAC in ?hmac= is checked against PAYMOB_HMAC_SECRET; a wrong or missing one gets 403.
    A signed callback whose amount or currency differs from the payment is logged and changes nothing.
    Not for the app: only Paymob calls this."""
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Expected JSON") from exc
    # BE-002: the only async route, because reading the body is async; the database work runs in a worker
    # thread so it never blocks the event loop (and with it every other request on this worker)
    return await run_in_threadpool(handle_paymob_callback, db, payload, request.query_params.get("hmac"))


def handle_paymob_callback(db: Session, payload: object, signature: str | None) -> dict:
    obj = payload.get("obj") if isinstance(payload, dict) else None
    if not isinstance(obj, dict):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing obj")
    if not paymob_signature_ok(obj, signature):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bad signature")
    order = obj.get("order") or {}
    ref = order.get("merchant_order_id") if isinstance(order, dict) else None
    payment = db.scalar(select(Payment).where(Payment.provider_ref == ref)) if ref else None
    if payment is None:
        log.warning("Paymob callback for an unknown payment: %s", ref)
        return {"received": True}
    if is_true(obj.get("pending")):
        return {"received": True}
    if not amount_matches(obj, payment):  # BE-008: the money must be what the booking costs, in its currency
        log.warning(
            "Paymob callback for payment %s ignored: amount or currency differ (got %s %s, expected %s %s)",
            payment.id, obj.get("amount_cents"), obj.get("currency"), payment.amount * 100, payment.currency,
        )  # fmt: skip
        return {"received": True}
    success = is_true(obj.get("success")) and not is_true(obj.get("is_voided")) and not is_true(obj.get("is_refunded"))
    data = obj.get("data") if isinstance(obj.get("data"), dict) else {}
    outcome = settle(
        db,
        payment,
        success,
        txn_id=str(obj.get("id")) if obj.get("id") is not None else None,
        reason=None if success else str(data.get("message") or "Declined by the card issuer"),
    )
    after_settle(db, payment, outcome)
    return {"received": True}
