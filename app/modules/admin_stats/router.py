"""Feature A1 · Admin overview. Owner: Person 3."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.usage import calls_today
from app.core import clock
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_role
from app.core.jobs import Job
from app.modules.accounts.models import User
from app.modules.admin_stats.schemas import (
    AIStats,
    BookingStats,
    CatalogStats,
    CityShare,
    CompanyStats,
    DayCount,
    NeedsAttention,
    OfferStats,
    ReviewStats,
    StatsOut,
    TripStats,
    UserStats,
)
from app.modules.ai_quality.models import NLQuery
from app.modules.ai_quality.router_admin import build_metrics
from app.modules.bookings.models import Booking
from app.modules.catalog.models import City
from app.modules.companies.models import Company, Review
from app.modules.hotels.models import Hotel
from app.modules.offers.models import Offer
from app.modules.offers.router_admin import LOW_PRICE_RATIO
from app.modules.offers.service import live_conditions
from app.modules.payments.models import Payment
from app.modules.places.models import Place
from app.modules.trips.models import Trip, TripDay

router = APIRouter(prefix="/admin", tags=["A1 · Admin overview"])


def grouped(db: Session, column) -> dict[str, int]:
    return {k: int(v) for k, v in db.execute(select(column, func.count()).group_by(column)).all()}


def count(db: Session, stmt) -> int:
    return int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)


def rounded(value, digits: int = 1) -> float | None:
    return round(float(value), digits) if value is not None else None


TREND_DAYS = 14


def trips_per_day(db: Session) -> list[DayCount]:
    """The last 14 days in Cairo time (BL-005), oldest first, with zero for days without trips."""
    today = clock.today()
    first = today - timedelta(days=TREND_DAYS - 1)
    day = func.date(func.timezone(clock.BUSINESS_TZ.key, Trip.created_at))
    counts = dict(db.execute(select(day, func.count(Trip.id)).where(day >= first).group_by(day)).all())
    days = [first + timedelta(days=i) for i in range(TREND_DAYS)]
    return [DayCount(date=d, trips=int(counts.get(d, 0))) for d in days]


def top_destinations(db: Session, total_trips: int, limit: int = 5) -> list[CityShare]:
    """Cities by how many different trips spend at least one day there."""
    trips = func.count(func.distinct(TripDay.trip_id)).label("trips")
    rows = db.execute(
        select(City.id, City.name, trips)
        .join(TripDay, TripDay.city_id == City.id)
        .group_by(City.id, City.name)
        .order_by(trips.desc(), City.name)
        .limit(limit)
    ).all()
    return [
        CityShare(city_id=cid, city_name=name, trips=int(n), share=round(n / total_trips, 3) if total_trips else 0)
        for cid, name, n in rows
    ]


def count_low_price_offers(db: Session) -> int:
    """Active offers under LOW_PRICE_RATIO of the median of the other live offers for the same hotel and room
    type (offers.service.market_median). PERF-003: two queries in all, not one per offer."""
    groups: dict[tuple[int, str], list[tuple[int, int]]] = defaultdict(list)
    for offer_id, hotel_id, room, price in db.execute(
        select(Offer.id, Offer.hotel_id, func.lower(Offer.room_type), Offer.price_per_night)
        .join(Company, Company.id == Offer.company_id)
        .where(live_conditions())
    ):
        groups[(hotel_id, room)].append((offer_id, price))
    low = 0
    for offer_id, hotel_id, room, price in db.execute(
        select(Offer.id, Offer.hotel_id, func.lower(Offer.room_type), Offer.price_per_night).where(
            Offer.status == "active"
        )
    ):
        others = [p for i, p in groups[(hotel_id, room)] if i != offer_id]
        if others and price < LOW_PRICE_RATIO * int(median(others)):
            low += 1
    return low


@router.get("/stats", response_model=StatsOut)
def stats(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)) -> StatsOut:
    """Why: the admin's first screen needs the health of the platform at a glance:
    users, trips built, companies by status, offers, catalog size, reviews, AI quality,
    and a needs_attention to-do list (pending companies, suspiciously cheap offers, scans to review,
    failed searches not fixed yet). Read-only counts from everyone's tables."""
    week_ago = datetime.now(UTC) - timedelta(days=7)
    roles = grouped(db, User.role)
    trip_status = grouped(db, Trip.status)
    companies = grouped(db, Company.status)
    offers = grouped(db, Offer.status)
    avg_days, avg_cost = db.execute(select(func.avg(Trip.days), func.avg(Trip.total_cost))).one()
    reviews_total, avg_rating = db.execute(select(func.count(Review.id), func.avg(Review.rating))).one()
    metrics = build_metrics(db)

    low_price = count_low_price_offers(db)

    booking_status = grouped(db, Booking.status)
    paid_revenue = db.scalar(select(func.coalesce(func.sum(Booking.total_price), 0)).where(Booking.status == "paid"))
    return StatsOut(
        bookings=BookingStats(
            total=sum(booking_status.values()),
            pending=booking_status.get("pending", 0),
            confirmed=booking_status.get("confirmed", 0),
            paid=booking_status.get("paid", 0),
            rejected=booking_status.get("rejected", 0),
            cancelled=booking_status.get("cancelled", 0),
            paid_revenue=int(paid_revenue or 0),
        ),
        users=UserStats(
            travelers=roles.get("traveler", 0),
            company_accounts=roles.get("company", 0),
            admins=roles.get("admin", 0),
            new_last_7_days=count(db, select(User.id).where(User.created_at >= week_ago)),
        ),
        trips=TripStats(
            total=sum(trip_status.values()),
            saved=trip_status.get("saved", 0),
            drafts=trip_status.get("draft", 0),
            shared=count(db, select(Trip.id).where(Trip.share_token.is_not(None))),
            created_last_7_days=count(db, select(Trip.id).where(Trip.created_at >= week_ago)),
            avg_days=rounded(avg_days),
            avg_total_cost=rounded(avg_cost, 0),
            per_day=trips_per_day(db),
        ),
        companies=CompanyStats(
            pending=companies.get("pending", 0),
            approved=companies.get("approved", 0),
            rejected=companies.get("rejected", 0),
            suspended=companies.get("suspended", 0),
        ),
        offers=OfferStats(
            active=offers.get("active", 0),
            paused=offers.get("paused", 0),
            flagged=offers.get("flagged", 0),
            hotels_with_offers=count(db, select(Offer.hotel_id).where(Offer.status == "active").distinct()),
            nights_booked_in_trips=count(db, select(TripDay.id).where(TripDay.offer_id.is_not(None))),
        ),
        catalog=CatalogStats(
            cities=count(db, select(City.id)), places=count(db, select(Place.id)), hotels=count(db, select(Hotel.id))
        ),
        reviews=ReviewStats(total=int(reviews_total), average_rating=rounded(avg_rating, 2)),
        ai=AIStats(
            search_success_rate=metrics.search.success_rate,
            scan_recognition_rate=round(metrics.scans.recognized / metrics.scans.total, 3)
            if metrics.scans.total
            else None,
            chat_keep_rate=metrics.chat.keep_rate,
        ),
        top_destinations=top_destinations(db, sum(trip_status.values())),
        needs_attention=NeedsAttention(
            pending_companies=companies.get("pending", 0),
            low_price_offers=low_price,
            scans_to_review=metrics.scans.waiting_review,
            failed_searches=count(
                db, select(NLQuery.id).where(NLQuery.status == "failed", NLQuery.fixed_sql.is_(None))
            ),
            stale_bookings=count(
                db,
                select(Booking.id).where(
                    Booking.status == "pending", Booking.created_at < datetime.now(UTC) - timedelta(hours=12)
                ),
            ),
            refunds_due=count(db, select(Payment.id).where(Payment.refund_due.is_(True))),
            ai_calls_today=calls_today(),
            ai_daily_limit=settings.llm_daily_limit,
            failed_jobs=count(db, select(Job.id).where(Job.status == "failed")),
            late_jobs=count(
                db, select(Job.id).where(Job.status == "queued", Job.run_at < datetime.now(UTC) - timedelta(minutes=5))
            ),
        ),
    )
