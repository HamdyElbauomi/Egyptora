"""Tables: users, account_tokens. Owner: Person 1."""

from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, CreatedAtMixin, IdMixin

USER_ROLES = ("traveler", "company", "admin")
TOKEN_PURPOSES = ("verify_email", "reset_password")


class User(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "users"

    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Enum(*USER_ROLES, name="user_role"), default="traveler")
    language: Mapped[str] = mapped_column(String(8), default="en", server_default="en")
    # set when the user opens the link in the confirmation email (or resets the password from an email link)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None


class AccountToken(IdMixin, CreatedAtMixin, Base):
    """A single-use link sent by email: confirm the address, or reset the password (SEC-013).
    Only a SHA-256 hash is stored; the token itself exists only in the email."""

    __tablename__ = "account_tokens"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(Enum(*TOKEN_PURPOSES, name="account_token_purpose"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
