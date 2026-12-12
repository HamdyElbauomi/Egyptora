"""Feature C7 · Booking requests (company portal)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.core.pagination import Page, PageParams, paginate
from app.modules.accounts.models import User
from app.modules.bookings.expiry import expire_first
from app.modules.bookings.models import Booking
from app.modules.bookings.schemas import BookingOut, BookingStatus, RejectIn
from app.modules.bookings.service import confirm, get_company_booking, notify, reject, to_booking_out
from app.modules.companies.service import company_of
from app.modules.offers.service import approved_company_of

router = APIRouter(prefix="/company/bookings", tags=["C7 · Company bookings"], dependencies=[Depends(expire_first)])
company_role = require_role("company")


@router.get("", response_model=Page[BookingOut])
def company_bookings(
    status: BookingStatus | None = None,
    params: PageParams = Depends(),
    user: User = Depends(company_role),
    db: Session = Depends(get_db),
) -> Page[BookingOut]:
    """Why: the company's booking requests. ?status=pending is the to-do list. Soonest check-in first."""
    company = company_of(db, user)
    stmt = select(Booking).where(Booking.company_id == company.id).order_by(Booking.check_in, Booking.id)
    if status:
        stmt = stmt.where(Booking.status == status)
    rows, total = paginate(db, stmt, params)
    return Page(data=[to_booking_out(db, b) for b in rows], page=params.page, limit=params.limit, total=total)


@router.post("/{booking_id}/confirm", response_model=BookingOut)
def confirm_booking(booking_id: int, user: User = Depends(company_role), db: Session = Depends(get_db)) -> BookingOut:
    """Why: the company has the room for these dates. Only approved companies can confirm.
    Then: the traveler gets an email and can pay (POST /bookings/{id}/pay)."""
    booking = get_company_booking(db, approved_company_of(db, user), booking_id, lock=True)
    confirm(booking)
    db.commit()
    notify(db, booking, "confirmed")
    return to_booking_out(db, booking)


@router.post("/{booking_id}/reject", response_model=BookingOut)
def reject_booking(
    booking_id: int, body: RejectIn, user: User = Depends(company_role), db: Session = Depends(get_db)
) -> BookingOut:
    """Why: no room on these dates (or another reason the traveler should read). Works until the booking is paid.
    Then: the traveler gets an email with the reason and can book another company's offer."""
    booking = get_company_booking(db, company_of(db, user), booking_id, lock=True)
    reject(booking, body.reason)
    db.commit()
    notify(db, booking, "rejected")
    return to_booking_out(db, booking)
