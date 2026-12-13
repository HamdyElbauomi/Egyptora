"""Feature A8 · All bookings (admin)."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.deps import require_role
from app.core.pagination import Page, PageParams, paginate
from app.modules.accounts.models import User
from app.modules.bookings.expiry import expire_first
from app.modules.bookings.models import Booking
from app.modules.bookings.schemas import BookingOut, BookingStatus, StaffCancelIn
from app.modules.bookings.service import cancel_by_staff, load_booking, notify, to_booking_out, to_booking_outs

router = APIRouter(prefix="/admin/bookings", tags=["A8 · Admin bookings"], dependencies=[Depends(expire_first)])


@router.get("", response_model=Page[BookingOut])
def all_bookings(
    status: BookingStatus | None = None,
    company_id: int | None = None,
    params: PageParams = Depends(),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Page[BookingOut]:
    """Why: the admin follows bookings across companies (for example, requests no company answers). Newest first."""
    stmt = select(Booking).order_by(Booking.created_at.desc(), Booking.id.desc())
    if status:
        stmt = stmt.where(Booking.status == status)
    if company_id is not None:
        stmt = stmt.where(Booking.company_id == company_id)
    rows, total = paginate(db, stmt, params)
    return Page(data=to_booking_outs(db, list(rows)), page=params.page, limit=params.limit, total=total)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_any_booking(
    booking_id: int,
    body: StaffCancelIn,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Why: the Egyptora team steps in (a dispute, a company that stopped answering, a hotel that closed). BL-003.
    Effect: cancels a pending, confirmed or paid booking; a paid one is refunded in full. The traveler and the
    company get an email with the reason, and the booking records which admin did it. 409 if it is already closed;
    502 and no change if the payment provider refuses the refund."""
    booking = load_booking(db, booking_id, lock=True)
    if booking is None:
        raise HTTPException(http.HTTP_404_NOT_FOUND, f"Booking {booking_id} not found")
    before = {"status": booking.status, "total_price": booking.total_price}
    cancel_by_staff(db, booking, body.reason, user, "admin")
    audit(db, user, "booking.cancel", "booking", booking.id, before=before,
          after={"status": booking.status, "reason": body.reason, "refunded": before["status"] == "paid"})  # fmt: skip
    db.commit()
    notify(db, booking, "cancelled_by_admin")
    return to_booking_out(db, booking)
