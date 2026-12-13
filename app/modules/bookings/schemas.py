"""Request/response shapes for bookings."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.offers.schemas import Board

BookingStatus = Literal["pending", "confirmed", "paid", "rejected", "cancelled", "expired"]


class BookingIn(BaseModel):
    offer_id: int
    check_in: date = Field(description="Today or later, inside the offer's valid dates")
    nights: int = Field(ge=1, le=30, examples=[3])
    rooms: int = Field(default=1, ge=1, le=10)
    guests: int = Field(default=2, ge=1, le=40)
    guest_name: str = Field(min_length=2, max_length=120, examples=["Sara Ali"])
    guest_phone: str = Field(min_length=6, max_length=40, examples=["+20 100 123 4567"])
    note: str | None = Field(default=None, max_length=1000, examples=["Late arrival, around 11 pm"])
    trip_id: int | None = Field(default=None, description="Your trip this stay belongs to, if any")
    accept_terms: Literal[True] = Field(description="PRIV-001: the traveler accepts the booking and refund policy")


class StaffCancelIn(BaseModel):
    reason: str = Field(min_length=5, max_length=500, examples=["The hotel closed for repairs on these dates"])


class CancelIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    accept_no_refund: bool = Field(
        default=False, description="Needed to cancel a paid booking after its free cancellation date (no refund)"
    )


class RejectIn(BaseModel):
    reason: str = Field(min_length=2, max_length=500, examples=["Fully booked on these dates"])


class BookingPaymentOut(BaseModel):
    id: int
    status: Literal["pending", "succeeded", "failed", "refunded"]
    provider: str
    amount: int
    created_at: datetime


class BookingOut(BaseModel):
    id: int
    status: BookingStatus
    offer_id: int | None
    hotel_id: int
    hotel_name: str
    city_name: str
    company_id: int
    company_name: str
    trip_id: int | None
    check_in: date
    check_out: date
    nights: int
    rooms: int
    guests: int
    guest_name: str
    guest_phone: str
    note: str | None
    room_type: str
    board: Board
    price_per_night: int
    total_price: int
    free_cancellation: bool
    cancellation_days: int | None
    free_cancellation_until: date | None = Field(description="Last day to cancel with a full refund; null if none")
    reject_reason: str | None
    cancel_reason: str | None
    created_at: datetime
    confirmed_at: datetime | None
    paid_at: datetime | None
    cancelled_at: datetime | None
    cancelled_by: Literal["traveler", "company", "admin", "system"] | None = Field(
        description="Who ended the booking: the traveler, the company, the admin, or system (it expired)"
    )
    payments: list[BookingPaymentOut]
    expires_at: datetime | None = Field(
        description="Pending: the company must answer by then. Confirmed: pay by then. Otherwise null (BL-002)"
    )
    can_pay: bool = Field(description="Confirmed and not paid yet")
    can_cancel: bool
