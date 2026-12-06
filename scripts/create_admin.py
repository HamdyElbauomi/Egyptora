"""Create an admin account, with a password only the person running this knows.

    ADMIN_EMAIL=you@example.com python -m scripts.create_admin

The password comes from ADMIN_PASSWORD, or is asked for (hidden, twice) when the variable is not set and the
command runs in a terminal. ADMIN_NAME is optional. This is how a server gets its first admin: scripts/seed.py
never creates one there (SEC-010). Refuses an email that already has an account, a password under 12
characters, and the development password from the README.
"""

import os
import sys
from datetime import UTC, datetime
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.accounts.models import User
from app.modules.accounts.seed import DEV_PASSWORD

MIN_ADMIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_BYTES = 72  # bcrypt's limit
_email = TypeAdapter(EmailStr)


class AdminRefused(Exception):
    """The admin can't be created as asked; the message says why."""


def create_admin(db: Session, email: str, password: str, name: str = "Egyptora Admin") -> User:
    """Adds the admin to the session (the caller commits). Never prints or stores the password itself."""
    try:
        email = _email.validate_python(email.strip()).lower()
    except ValidationError as exc:
        raise AdminRefused("ADMIN_EMAIL is not a valid email address") from exc
    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise AdminRefused(f"the password must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters")
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise AdminRefused(f"the password must be at most {MAX_PASSWORD_BYTES} bytes")
    if password == DEV_PASSWORD:
        raise AdminRefused("the development password is public; choose another")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise AdminRefused(f"{email} already has an account")
    user = User(
        email=email,
        name=name.strip() or "Egyptora Admin",
        role="admin",
        password_hash=hash_password(password),
        email_verified_at=datetime.now(UTC),  # chosen by whoever runs the server
    )
    db.add(user)
    db.flush()
    return user


def read_password() -> str:
    password = os.environ.get("ADMIN_PASSWORD")
    if password:
        return password
    if not sys.stdin.isatty():
        raise AdminRefused("set ADMIN_PASSWORD, or run this in a terminal to type it")
    password = getpass("Admin password: ")
    if getpass("Again: ") != password:
        raise AdminRefused("the two passwords don't match")
    return password


def main() -> None:
    try:
        email = os.environ.get("ADMIN_EMAIL", "")
        if not email:
            raise AdminRefused("set ADMIN_EMAIL")
        password = read_password()
        with SessionLocal() as db:
            user = create_admin(db, email, password, os.environ.get("ADMIN_NAME", "Egyptora Admin"))
            db.commit()
    except AdminRefused as exc:
        sys.exit(f"admin not created: {exc}")
    print(f"admin created: {user.email} (id {user.id})")


if __name__ == "__main__":
    main()
