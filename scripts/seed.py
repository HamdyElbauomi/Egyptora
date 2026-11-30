"""Fill a fresh database with sample data (fake companies, hotels, offers, trips).

    python -m scripts.seed

Where it runs (seed_plan):
- ENVIRONMENT=dev or test: every sample account, admin included, gets the development password from the README.
- ENVIRONMENT=prod with DEMO_MODE=true (a public demo): every sample account gets SEED_PASSWORD (12+ characters,
  set it only for this command), and no admin is seeded: create it with python -m scripts.create_admin.
- ENVIRONMENT=prod without DEMO_MODE: refused. A live site starts empty.

Order matters: users and companies, then cities, then places/hotels, then offers, then trips.
Each seed function must be safe to run twice (check before inserting).
"""

import os
import sys
from dataclasses import dataclass

import app.models  # noqa: F401
from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.modules.accounts import seed as accounts_seed
from app.modules.ai_quality import seed as ai_quality_seed
from app.modules.catalog import seed as catalog_seed
from app.modules.hotels import seed as hotels_seed
from app.modules.landing import seed as landing_seed
from app.modules.offers import seed as offers_seed
from app.modules.places import seed as places_seed
from app.modules.trips import seed as trips_seed

MIN_SEED_PASSWORD_LENGTH = 12


class SeedRefused(Exception):
    """The seed must not run with these settings; the message says why and what to do."""


@dataclass
class SeedPlan:
    password: str
    with_admin: bool


def seed_plan(s: Settings, env: dict[str, str]) -> SeedPlan:
    if s.environment != "prod":
        return SeedPlan(accounts_seed.DEV_PASSWORD, with_admin=True)
    if not s.demo_mode:
        raise SeedRefused(
            "ENVIRONMENT=prod without DEMO_MODE: a live site starts empty, with no sample data. "
            "Create the first admin with: python -m scripts.create_admin"
        )
    password = env.get("SEED_PASSWORD", "")
    if len(password) < MIN_SEED_PASSWORD_LENGTH or password == accounts_seed.DEV_PASSWORD:
        raise SeedRefused(
            f"A demo server needs SEED_PASSWORD (at least {MIN_SEED_PASSWORD_LENGTH} characters, not the "
            "development password) for the sample travelers and companies"
        )
    return SeedPlan(password, with_admin=False)


# After accounts + companies (Person 1), which main() seeds first with the plan's password.
STEPS = [
    ("cities + interests (Person 3)", catalog_seed.seed),
    ("places (Person 4)", places_seed.seed),
    ("hotels (Person 5)", hotels_seed.seed),
    ("search training examples (Person 5)", ai_quality_seed.seed),
    ("offers (Person 6)", offers_seed.seed),
    ("sample trip (Person 2)", trips_seed.seed),
    ("ready-made trips for the landing page", landing_seed.seed),
]


def main() -> None:
    try:
        plan = seed_plan(settings, dict(os.environ))
    except SeedRefused as exc:
        sys.exit(f"seed refused: {exc}")
    with SessionLocal() as db:
        accounts_seed.seed(db, password=plan.password, with_admin=plan.with_admin)
        db.commit()
        print("seeded: accounts + companies (Person 1)")
        for label, step in STEPS:
            step(db)
            db.commit()
            print(f"seeded: {label}")
    if not plan.with_admin:
        print("no admin seeded: create one with python -m scripts.create_admin")


if __name__ == "__main__":
    main()
