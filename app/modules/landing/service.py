"""Landing page content: the ready-made trips and the offer of the week."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.catalog.models import City, Interest
from app.modules.catalog.service import ensure_interests_exist
from app.modules.companies.models import Company
from app.modules.companies.service import to_public_out
from app.modules.hotels.models import Hotel
from app.modules.landing.models import TripTemplate, TripTemplateCity, TripTemplateInterest
from app.modules.landing.schemas import FeaturedOfferOut, LandingStats, NamedRef, TemplateOut
from app.modules.offers.models import Offer
from app.modules.offers.ranking import OfferForRanking, rank
from app.modules.offers.service import live_conditions
from app.modules.places.models import Place

# An offer changed in this window makes its room a candidate for "this week"; older rooms are the fallback.
FRESH_DAYS = 7


# ---------- ready-made trips ----------


def get_template_or_404(db: Session, template_id: int) -> TripTemplate:
    template = db.get(TripTemplate, template_id)
    if template is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Ready-made trip {template_id} not found")
    return template


def ensure_cities_exist(db: Session, city_ids: list[int]) -> None:
    found = set(db.scalars(select(City.id).where(City.id.in_(city_ids))))
    missing = sorted(set(city_ids) - found)
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown city ids: {missing}")


def set_links(db: Session, template: TripTemplate, city_ids: list[int] | None, interest_ids: list[int] | None):
    """Replaces the template's cities (kept in the order given, repeats dropped) and/or interests."""
    if city_ids is not None:
        ensure_cities_exist(db, city_ids)
        db.query(TripTemplateCity).filter_by(template_id=template.id).delete()
        for i, city_id in enumerate(dict.fromkeys(city_ids)):
            db.add(TripTemplateCity(template_id=template.id, city_id=city_id, position=i))
    if interest_ids is not None:
        ensure_interests_exist(db, interest_ids)
        db.query(TripTemplateInterest).filter_by(template_id=template.id).delete()
        for interest_id in dict.fromkeys(interest_ids):
            db.add(TripTemplateInterest(template_id=template.id, interest_id=interest_id))


def to_template_out(db: Session, template: TripTemplate) -> TemplateOut:
    return to_template_outs(db, [template])[0]


def to_template_outs(db: Session, templates: list[TripTemplate]) -> list[TemplateOut]:
    """PERF-003: two queries for any number of templates (their cities, their interests)."""
    ids = [t.id for t in templates]
    cities: dict[int, list] = {i: [] for i in ids}
    for template_id, city_id, name in db.execute(
        select(TripTemplateCity.template_id, City.id, City.name)
        .join(City, City.id == TripTemplateCity.city_id)
        .where(TripTemplateCity.template_id.in_(ids))
        .order_by(TripTemplateCity.position)
    ):
        cities[template_id].append((city_id, name))
    interests: dict[int, list] = {i: [] for i in ids}
    for template_id, interest_id, name in db.execute(
        select(TripTemplateInterest.template_id, Interest.id, Interest.name)
        .join(Interest, Interest.id == TripTemplateInterest.interest_id)
        .where(TripTemplateInterest.template_id.in_(ids))
        .order_by(Interest.name)
    ):
        interests[template_id].append((interest_id, name))
    return [_template_out(t, cities[t.id], interests[t.id]) for t in templates] if ids else []


def _template_out(template: TripTemplate, cities: list, interests: list) -> TemplateOut:
    return TemplateOut(
        id=template.id,
        title=template.title,
        summary=template.summary,
        days=template.days,
        budget_level=template.budget_level,
        cities=[NamedRef(id=i, name=n) for i, n in cities],
        interests=[NamedRef(id=i, name=n) for i, n in interests],
        image_url=template.image_url,
        position=template.position,
        is_active=template.is_active,
        created_at=template.created_at,
    )


def list_templates(db: Session, *, active_only: bool) -> list[TemplateOut]:
    stmt = select(TripTemplate).order_by(TripTemplate.position, TripTemplate.id)
    if active_only:
        stmt = stmt.where(TripTemplate.is_active.is_(True))
    return to_template_outs(db, list(db.scalars(stmt)))


# ---------- offer of the week ----------


def featured_offer(db: Session, now: datetime | None = None) -> FeaturedOfferOut | None:
    """The room where comparing companies saves the most per night, and its best-value offer.

    Rooms (same hotel and room type) with two or more live offers compete on the gap between their most and
    least expensive offer. Rooms where an offer changed in the last week go first, so the pick moves as
    companies update prices. With no room sold by two companies, the single offer from the most trusted
    company is shown, with no saving."""
    now = now or datetime.now(UTC)
    rows = db.execute(
        select(Offer, Company, Hotel, City.name)
        .join(Company, Company.id == Offer.company_id)
        .join(Hotel, Hotel.id == Offer.hotel_id)
        .join(City, City.id == Hotel.city_id)
        .where(live_conditions())
    ).all()
    if not rows:
        return None

    rooms: dict[tuple[int, str], list] = {}
    for row in rows:
        rooms.setdefault((row[0].hotel_id, row[0].room_type.strip().lower()), []).append(row)

    fresh_since = now - timedelta(days=FRESH_DAYS)

    def room_key(group: list):
        prices = [r[0].price_per_night for r in group]
        fresh = any(r[0].updated_at and r[0].updated_at >= fresh_since for r in group)
        competing = len(group) >= 2
        return (competing, fresh and competing, max(prices) - min(prices), len(group), group[0][2].stars or 0)

    group = max(rooms.values(), key=room_key)
    ranking = rank(
        [
            OfferForRanking(
                o.id, o.price_per_night, float(c.trust_score) if c.trust_score else None, o.free_cancellation
            )
            for o, c, _, _ in group
        ]
    )
    if len(group) >= 2:
        pick_id = ranking["best_value"]
        offer, company, hotel, city_name = next(r for r in group if r[0].id == pick_id)
    else:
        offer, company, hotel, city_name = max(
            (r for g in rooms.values() for r in g), key=lambda r: (float(r[1].trust_score or 0), -r[0].price_per_night)
        )
        group = rooms[(offer.hotel_id, offer.room_type.strip().lower())]
    highest = max(r[0].price_per_night for r in group)
    return FeaturedOfferOut(
        offer_id=offer.id,
        hotel_id=hotel.id,
        hotel_name=hotel.name,
        hotel_stars=hotel.stars,
        hotel_image_url=hotel.image_url,
        city_name=city_name,
        room_type=offer.room_type,
        price_per_night=offer.price_per_night,
        board=offer.board,
        free_cancellation=offer.free_cancellation,
        airport_pickup=offer.airport_pickup,
        company=to_public_out(company),
        is_best_value=len(group) >= 2 and offer.id == ranking["best_value"],
        offers_count=len(group),
        highest_price=highest,
        saving_per_night=highest - offer.price_per_night,
    )


def landing_stats(db: Session) -> LandingStats:
    hotels_with_offers = db.scalar(
        select(func.count(func.distinct(Offer.hotel_id)))
        .select_from(Offer)
        .join(Company, Company.id == Offer.company_id)
        .where(live_conditions())
    )
    return LandingStats(
        verified_companies=db.scalar(select(func.count()).where(Company.status == "approved")) or 0,
        hotels_with_offers=hotels_with_offers or 0,
        places=db.scalar(select(func.count(Place.id))) or 0,
        cities=db.scalar(select(func.count(City.id))) or 0,
    )
