"""Seed: the three ready-made trips the landing page started with. Safe to run twice (matched by title)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalog.models import City, Interest
from app.modules.landing.models import TripTemplate
from app.modules.landing.service import set_links

# title, summary, days, budget, cities in order, interests
TEMPLATES = [
    (
        "Classic Egypt",
        "Pyramids, temples and a felucca on the Nile: the trip most first-timers love.",
        9, "mid", ["Cairo & Giza", "Luxor", "Aswan"], ["History & monuments", "Photography"],
    ),
    (
        "Nile & Red Sea",
        "Three days of temples, then four of reefs and quiet beaches.",
        7, "mid", ["Luxor", "Aswan", "Hurghada"], ["History & monuments", "Sea & beaches"],
    ),
    (
        "Cairo long weekend",
        "Old Cairo, Khan el-Khalili and the pyramids at sunrise.",
        3, "low", ["Cairo & Giza"], ["History & monuments", "Food & markets"],
    ),
]  # fmt: skip


def seed(db: Session) -> None:
    cities = {c.name: c.id for c in db.scalars(select(City))}
    interests = {i.name: i.id for i in db.scalars(select(Interest))}
    for position, (title, summary, days, budget, city_names, interest_names) in enumerate(TEMPLATES):
        if db.scalar(select(TripTemplate.id).where(TripTemplate.title == title)) is not None:
            continue
        city_ids = [cities[n] for n in city_names if n in cities]
        if not city_ids:
            continue
        template = TripTemplate(title=title, summary=summary, days=days, budget_level=budget, position=position)
        db.add(template)
        db.flush()
        set_links(db, template, city_ids, [interests[n] for n in interest_names if n in interests])
