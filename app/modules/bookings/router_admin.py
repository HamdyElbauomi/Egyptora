"""Feature A8 · All bookings (admin)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.core.pagination import Page, PageParams, paginate
from app.modules.accounts.models import User
from app.modules.bookings.expiry import expire_first
from app.modules.bookings.models import Booking
from app.modules.bookings.schemas import BookingOut, BookingStatus
from app.modules.bookings.service import to_booking_out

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
    return Page(data=[to_booking_out(db, b) for b in rows], page=params.page, limit=params.limit, total=total)
