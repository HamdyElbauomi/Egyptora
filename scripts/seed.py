"""Fill a database with the catalog and, outside a live site, sample data.

    python -m scripts.seed              # catalog + sample data (development, tests, a DEMO_MODE server)
    python -m scripts.seed --catalog    # catalog only: what a live site needs, runs anywhere

The catalog is real reference data with no accounts: cities, interests, places with verified info,
hotel-search training examples and the landing page's ready-made trips.
Sample data is fake: travelers, companies, an admin, hotels with made-up names, offers, a sample trip and a
finished paid stay to review.

Where sample data may go (seed_plan):
- ENVIRONMENT=dev or test: every sample account, admin included, gets the development password from the README.
- ENVIRONMENT=staging or prod with DEMO_MODE=true (a public demo): every sample account gets SEED_PASSWORD
  (12+ characters, set it only for this command), and no admin is seeded: create it with
  python -m scripts.create_admin.
- ENVIRONMENT=staging or prod without DEMO_MODE: refused. A live site gets the catalog only (--catalog).

Each seed function must be safe to run twice (check before inserting).
"""

import argparse
import os
import sys
from dataclasses import dataclass

import app.models  # noqa: F401
from app.ai.rag import index as rag_index
from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.modules.accounts import seed as accounts_seed
from app.modules.ai_quality import seed as ai_quality_seed
from app.modules.bookings import seed as bookings_seed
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
    if not s.deployed:
        return SeedPlan(accounts_seed.DEV_PASSWORD, with_admin=True)
    if not s.demo_mode:
        raise SeedRefused(
            f"ENVIRONMENT={s.environment} without DEMO_MODE: a live site gets no sample data. Seed the catalog with "
            "python -m scripts.seed --catalog, and create the first admin with python -m scripts.create_admin"
        )
    password = env.get("SEED_PASSWORD", "")
    if len(password) < MIN_SEED_PASSWORD_LENGTH or password == accounts_seed.DEV_PASSWORD:
        raise SeedRefused(
            f"A demo server needs SEED_PASSWORD (at least {MIN_SEED_PASSWORD_LENGTH} characters, not the "
            "development password) for the sample travelers and companies"
        )
    return SeedPlan(password, with_admin=False)


# Real reference data, in dependency order. No accounts.
CATALOG_STEPS = [
    ("cities + interests (Person 3)", catalog_seed.seed),
    ("places (Person 4)", places_seed.seed),
    ("search training examples (Person 5)", ai_quality_seed.seed),
    ("ready-made trips for the landing page", landing_seed.seed),
    # AI-006: questions only read the index, so build the places' passages now (no embeddings: offline and free;
    # python -m scripts.build_knowledge adds them)
    ("passages for place Q&A and the chat", lambda db: rag_index.sync(db)),
]
# Fake data, after the accounts + companies that main() seeds first with the plan's password.
SAMPLE_STEPS = [
    ("hotels (Person 5)", hotels_seed.seed),
    ("offers (Person 6)", offers_seed.seed),
    ("sample trip (Person 2)", trips_seed.seed),
    ("a finished, paid stay to review (Person 1)", bookings_seed.seed),
]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.seed", description=__doc__.split("\n")[0])
    parser.add_argument("--catalog", action="store_true", help="only the catalog (no accounts, no fake data)")
    catalog_only = parser.parse_args(argv).catalog
    plan = None
    if not catalog_only:
        try:
            plan = seed_plan(settings, dict(os.environ))
        except SeedRefused as exc:
            sys.exit(f"seed refused: {exc}")
    with SessionLocal() as db:
        steps = CATALOG_STEPS
        if plan is not None:
            accounts_seed.seed(db, password=plan.password, with_admin=plan.with_admin)
            db.commit()
            print("seeded: accounts + companies (Person 1)")
            steps = CATALOG_STEPS + SAMPLE_STEPS
        for label, step in steps:
            step(db)
            db.commit()
            print(f"seeded: {label}")
    if plan is not None and not plan.with_admin:
        print("no admin seeded: create one with python -m scripts.create_admin")


if __name__ == "__main__":
    main()
