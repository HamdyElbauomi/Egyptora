"""Starting a payment, settling it (success or failure) and refunds."""

import logging
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import event
from app.modules.accounts.models import User
from app.modules.bookings.expiry import expire_if_due
from app.modules.bookings.models import Booking
from app.modules.bookings.service import load_booking, mark_paid, now
from app.modules.hotels.models import Hotel
from app.modules.payments.models import Payment
from app.modules.payments.providers import PaymentError, current_provider, provider_named
from app.modules.payments.schemas import PaymentOut

log = logging.getLogger("egyptora.payments")


def to_payment_out(db: Session, payment: Payment) -> PaymentOut:
    booking_status = db.scalar(select(Booking.status).where(Booking.id == payment.booking_id))
    return PaymentOut(
        id=payment.id,
        booking_id=payment.booking_id,
        amount=payment.amount,
        currency=payment.currency,
        provider=payment.provider,
        status=payment.status,
        checkout_url=payment.checkout_url,
        failure_reason=payment.failure_reason,
        created_at=payment.created_at,
        paid_at=payment.paid_at,
        refunded_at=payment.refunded_at,
        booking_status=booking_status or "",
    )


REUSE_PENDING_FOR = timedelta(minutes=30)  # a checkout link this recent is still good to send again


def start_payment(db: Session, user: User, booking: Booking) -> tuple[Payment, bool]:
    """Returns the payment and whether it is new. The booking must be locked (BE-003).
    BE-004: pressing Pay again within 30 minutes returns the same pending payment and checkout link, so a double
    click or a retry doesn't open two payments for one booking. After that a new attempt is made; the old one can
    still settle, and money arriving for a booking that is already paid is refunded (settle)."""
    if expire_if_due(booking):  # BL-002: past the 24 hours to pay, or the check-in day has passed
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, f"This booking has expired: {booking.cancel_reason}")
    if booking.status != "confirmed":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Wait for the company to confirm" if booking.status == "pending" else f"Booking is {booking.status}",
        )
    provider = current_provider()
    recent = db.scalar(
        select(Payment)
        .where(
            Payment.booking_id == booking.id,
            Payment.status == "pending",
            Payment.provider == provider.name,
            Payment.checkout_url.is_not(None),
            Payment.created_at > now() - REUSE_PENDING_FOR,
        )
        .order_by(Payment.id.desc())
    )
    if recent is not None:
        return recent, False
    payment = Payment(booking_id=booking.id, user_id=user.id, amount=booking.total_price, provider=provider.name)
    db.add(payment)
    db.flush()
    hotel_name = db.scalar(select(Hotel.name).where(Hotel.id == booking.hotel_id)) or "Hotel"
    try:
        checkout = provider.start(payment, booking, user, hotel_name)
    except PaymentError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Payment could not start: {exc}") from exc
    payment.provider_ref, payment.checkout_url = checkout.provider_ref, checkout.checkout_url
    return payment, True


def settle(
    db: Session, payment: Payment, success: bool, *, txn_id: str | None = None, reason: str | None = None
) -> str:
    """Records the provider's answer. Safe to call twice with the same answer (webhooks repeat).
    Returns what happened: "paid", "failed", "refunded" (paid after the booking was cancelled), or "ignored".
    Locks the booking, then the payment, and reads both again (BE-003): a callback arriving while the traveler
    cancels or the company rejects waits for that to finish, and a repeated callback sees the first one's result."""
    booking = load_booking(db, payment.booking_id, lock=True)
    db.refresh(payment, with_for_update=True)
    if payment.status != "pending":
        return "ignored"
    if txn_id:
        payment.provider_txn_id = txn_id
    if not success:
        payment.status, payment.failure_reason = "failed", reason or "The payment was declined"
        event("payment.failed", payment_id=payment.id, provider=payment.provider)
        return "failed"
    payment.status, payment.paid_at = "succeeded", now()
    if booking is not None and booking.status == "confirmed":
        mark_paid(booking)
        event("payment.succeeded", payment_id=payment.id, provider=payment.provider)
        return "paid"
    # the money arrived for a booking that is no longer waiting for it (cancelled, rejected or paid twice)
    try:
        provider_named(payment.provider).refund(payment)
        payment.status, payment.refunded_at = "refunded", now()
        event("payment.refunded_late", payment_id=payment.id, provider=payment.provider)
        return "refunded"
    except PaymentError as exc:
        # BE-010: the traveler paid for nothing. The admin overview counts these and the admin retries the refund.
        payment.failure_reason = f"Paid after the booking closed; refund failed, refund it by hand: {exc}"
        payment.refund_due = True
        event("refund.failed", payment_id=payment.id, provider=payment.provider)
        log.error(
            "payment %s for closed booking %s: automatic refund failed (%s); listed for the admin to refund",
            payment.id, payment.booking_id, exc.__class__.__name__,
        )  # fmt: skip
        return "ignored"


def retry_refund(db: Session, payment: Payment) -> None:
    """The admin retries a refund that failed (BE-010). Locks the booking, then the payment (BE-003).
    409 unless the payment is still waiting for one; 502, and still listed, if the provider refuses again."""
    load_booking(db, payment.booking_id, lock=True)
    db.refresh(payment, with_for_update=True)
    if not payment.refund_due or payment.status != "succeeded":
        raise HTTPException(status.HTTP_409_CONFLICT, "This payment doesn't need a refund")
    try:
        provider_named(payment.provider).refund(payment)
    except PaymentError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Refund failed again: {exc}") from exc
    payment.status, payment.refunded_at, payment.refund_due = "refunded", now(), False
    payment.failure_reason = None


def refund_booking(db: Session, booking: Booking) -> None:
    """Refunds the booking's successful payment. Raises 502 (and changes nothing) when the provider refuses."""
    payment = db.scalar(
        select(Payment).where(Payment.booking_id == booking.id, Payment.status == "succeeded").order_by(Payment.id)
    )
    if payment is None:
        return
    try:
        provider_named(payment.provider).refund(payment)
    except PaymentError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Refund failed, try again later: {exc}") from exc
    payment.status, payment.refunded_at = "refunded", now()
