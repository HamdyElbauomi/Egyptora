"""Request/response shapes for payments."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PaymentStatus = Literal["pending", "succeeded", "failed", "refunded"]


class PaymentOut(BaseModel):
    id: int
    booking_id: int
    amount: int
    currency: str
    provider: str = Field(description="fake (test payments, no real money) or paymob")
    status: PaymentStatus
    checkout_url: str | None = Field(description="Send the traveler here to pay")
    failure_reason: str | None
    created_at: datetime
    paid_at: datetime | None
    refunded_at: datetime | None
    booking_status: str


class FakeCompleteIn(BaseModel):
    success: bool = Field(default=True, description="false tries the declined-card path")
