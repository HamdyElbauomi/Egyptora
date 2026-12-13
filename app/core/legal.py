"""Policies and the consent people give to them (PRIV-001). Owner: Person 1 (shared).

The texts live in the frontend (/privacy, /terms, /refunds). Their version is the date they last changed; when a
text changes, bump its version here and in frontend/src/features/legal/content.ts together.

- Signing up (traveler or company) requires accepting the terms of service and the privacy policy, stored as a
  "terms" consent with TERMS_VERSION.
- Requesting a booking requires accepting the booking and refund policy, stored as a "booking" consent with
  BOOKING_VERSION and the booking id.
- When TERMS_VERSION changes, GET /me says needs_terms and the app asks once more (POST /me/consents).

The consent rows are the proof: who, which version, when. They are deleted with the account (PRIV-002).
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.database import Base, IdMixin

TERMS_VERSION = "2026-12-13"  # terms of service + privacy policy, accepted together
BOOKING_VERSION = "2026-12-13"  # booking, cancellation and refund policy
CONTACT_EMAIL = "egyptora1@gmail.com"
CONSENT_KINDS = ("terms", "booking")


class Consent(IdMixin, Base):
    __tablename__ = "consents"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # terms | booking
    version: Mapped[str] = mapped_column(String(20))
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"), index=True)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def record(db: Session, user_id: int, kind: str, booking_id: int | None = None) -> Consent:
    """Stores that this user accepted the current version of a policy, now. The caller commits."""
    version = TERMS_VERSION if kind == "terms" else BOOKING_VERSION
    consent = Consent(user_id=user_id, kind=kind, version=version, booking_id=booking_id)
    db.add(consent)
    return consent


def needs_terms(db: Session, user_id: int) -> bool:
    """True when the user hasn't accepted the current terms and privacy policy (new version, or an older account)."""
    return (
        db.scalar(
            select(Consent.id).where(
                Consent.user_id == user_id, Consent.kind == "terms", Consent.version == TERMS_VERSION
            )
        )
        is None
    )
