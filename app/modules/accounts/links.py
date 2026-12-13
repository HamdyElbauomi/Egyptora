"""Email links: confirm the email address, reset the password (SEC-013). Owner: Person 1.

Why: an account must prove it owns its email before the app relies on it (bookings send their updates there,
companies are reached there), and a traveler who forgets the password needs a way back in.

How:
- issue() makes a random 256-bit token, stores only its SHA-256 hash with an expiry, and voids the user's
  earlier unused tokens for the same purpose. The token itself only ever exists in the email.
- consume() accepts a token once, before it expires, for the purpose it was made for.
- The emails link to the frontend (settings.frontend_url), which posts the token back to the API.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.mailer import send_email
from app.modules.accounts.models import AccountToken, User

LIFETIME = {"verify_email": timedelta(hours=48), "reset_password": timedelta(minutes=30)}
INVALID = "This link is not valid or has expired. Ask for a new one."


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue(db: Session, user: User, purpose: str) -> str:
    """Returns the token to put in the email. The caller commits."""
    now = datetime.now(UTC)
    db.execute(
        update(AccountToken)
        .where(AccountToken.user_id == user.id, AccountToken.purpose == purpose, AccountToken.used_at.is_(None))
        .values(used_at=now)
    )
    token = secrets.token_urlsafe(32)
    db.add(AccountToken(user_id=user.id, purpose=purpose, token_hash=_hash(token), expires_at=now + LIFETIME[purpose]))
    db.flush()
    return token


def consume(db: Session, token: str, purpose: str) -> User:
    """Marks the token used and returns its user, or raises 400. The caller commits."""
    row = db.scalar(
        select(AccountToken)
        .where(AccountToken.token_hash == _hash(token), AccountToken.purpose == purpose)
        .with_for_update()
    )
    now = datetime.now(UTC)
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID)
    row.used_at = now
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID)
    return user


def send_verification(user: User, token: str) -> None:
    link = f"{settings.frontend_url.rstrip('/')}/verify-email?token={token}"
    send_email(
        user.email,
        "Confirm your email for Egyptora",
        f"Hello {user.name},\n\nPlease confirm this email address for your Egyptora account:\n{link}\n\n"
        "The link works for 48 hours. If you didn't create an account, you can ignore this email.\n",
        template="account.verify_email",
    )


def send_password_reset(user: User, token: str) -> None:
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
    send_email(
        user.email,
        "Reset your Egyptora password",
        f"Hello {user.name},\n\nSomeone (hopefully you) asked to reset the password of your Egyptora account.\n"
        f"Choose a new password here:\n{link}\n\n"
        "The link works for 30 minutes and only once. If you didn't ask, ignore this email: your password stays.\n",
        template="account.reset_password",
    )
