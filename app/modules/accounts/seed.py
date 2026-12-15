"""Seed: 1 admin, 3 travelers, 4 company users + approved companies. Owner: Person 1.

Dev logins (password for all: DEV_PASSWORD below, also in the README):
  admin@egyptora.dev, traveler1@egyptora.dev .. traveler3@egyptora.dev,
  sunrise@egyptora.dev, bluelotus@egyptora.dev, nilehorizon@egyptora.dev, pharaohpath@egyptora.dev

On a server (ENVIRONMENT=staging or prod) scripts/seed.py only runs for a DEMO_MODE site: there the password comes from
SEED_PASSWORD and no admin is seeded (create it with python -m scripts.create_admin). See scripts/seed.py.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.modules.accounts.models import User
from app.modules.companies.models import Company

DEV_PASSWORD = "egyptora123"  # public: development and tests only

COMPANIES = [
    ("sunrise", "Sunrise Travel", 4.4),
    ("bluelotus", "Blue Lotus Tours", 4.2),
    ("nilehorizon", "Nile Horizon", 4.5),
    ("pharaohpath", "Pharaoh Path", 3.9),
]


def _user(db: Session, email: str, name: str, role: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            name=name,
            role=role,
            password_hash=hash_password(password),
            email_verified_at=datetime.now(UTC),  # sample accounts: their addresses are not real inboxes
        )
        db.add(user)
        db.flush()
    return user


def seed(db: Session, password: str = DEV_PASSWORD, with_admin: bool = True) -> None:
    admin = _user(db, "admin@egyptora.dev", "Egyptora Admin", "admin", password) if with_admin else None
    for i in range(1, 4):
        _user(db, f"traveler{i}@egyptora.dev", f"Traveler {i}", "traveler", password)
    for slug, name, score in COMPANIES:
        owner = _user(db, f"{slug}@egyptora.dev", name, "company", password)
        if db.scalar(select(Company).where(Company.owner_user_id == owner.id)) is None:
            db.add(
                Company(
                    owner_user_id=owner.id,
                    name=name,
                    license_no=f"ETA-{slug.upper()}",
                    status="approved",
                    initial_score=score,
                    trust_score=score,
                    approved_by=admin.id if admin else None,
                    approved_at=datetime.now(UTC),
                )
            )
