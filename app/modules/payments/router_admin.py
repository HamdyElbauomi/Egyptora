"""Feature A8 · Payments that need a refund by hand (admin). BE-010."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.deps import require_role
from app.modules.bookings.models import Booking
from app.modules.companies.models import Company
from app.modules.payments.models import Payment
from app.modules.payments.schemas import PaymentOut
from app.modules.payments.service import retry_refund, to_payment_out

router = APIRouter(
    prefix="/admin/payments", tags=["A8 · Admin bookings"], dependencies=[Depends(require_role("admin"))]
)


class RefundDueOut(BaseModel):
    payment_id: int
    booking_id: int
    booking_status: str
    company_name: str
    amount: int
    currency: str
    provider: str
    paid_at: datetime | None
    failure_reason: str | None


@router.get("/refunds-due", response_model=list[RefundDueOut])
def refunds_due(db: Session = Depends(get_db)) -> list[RefundDueOut]:
    """Why: money arrived for a booking that was already closed (cancelled, rejected, expired, or paid by another
    attempt) and the automatic refund failed. The traveler is owed it. Oldest first.
    Then: POST /admin/payments/{id}/refund once the provider works again, or refund it in the provider's dashboard."""
    rows = db.execute(
        select(Payment, Booking.status, Company.name)
        .join(Booking, Booking.id == Payment.booking_id)
        .join(Company, Company.id == Booking.company_id)
        .where(Payment.refund_due.is_(True))
        .order_by(Payment.paid_at, Payment.id)
    ).all()
    return [
        RefundDueOut(
            payment_id=p.id,
            booking_id=p.booking_id,
            booking_status=booking_status,
            company_name=company,
            amount=p.amount,
            currency=p.currency,
            provider=p.provider,
            paid_at=p.paid_at,
            failure_reason=p.failure_reason,
        )
        for p, booking_status, company in rows
    ]


@router.post("/{payment_id}/refund", response_model=PaymentOut)
def refund_again(payment_id: int, db: Session = Depends(get_db)) -> PaymentOut:
    """Why: retries the automatic refund that failed. 409 if this payment isn't waiting for a refund;
    502 (and it stays listed) if the provider refuses again."""
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Payment {payment_id} not found")
    before = {"status": payment.status, "refund_due": True, "amount": payment.amount}
    retry_refund(db, payment)
    audit(db, None, "payment.refund", "payment", payment.id, before=before,
          after={"status": payment.status, "refund_due": payment.refund_due})  # fmt: skip
    db.commit()
    return to_payment_out(db, payment)
