"""Copy a shared trip into another traveler's account ("Copy to my trips")."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.accounts.models import User
from app.modules.trips.models import Trip, TripCity, TripDay, TripInterest, TripItem
from app.modules.trips.totals import recalculate_total

TRIP_FIELDS = ("title", "start_date", "days", "budget_level", "budget_total", "suggest_destinations", "travelers")
ITEM_FIELDS = ("place_id", "type", "start_time", "end_time", "note", "cost", "position")


def copy_trip(db: Session, source: Trip, user: User, *, include_notes: bool = True) -> Trip:
    """A new draft for `user` with the same days, stops and hotels. The share link is not copied, nor the stops'
    notes unless the owner shared them (SEC-016)."""
    trip = Trip(user_id=user.id, **{f: getattr(source, f) for f in TRIP_FIELDS})
    db.add(trip)
    db.flush()
    for link in db.scalars(select(TripInterest).where(TripInterest.trip_id == source.id)):
        db.add(TripInterest(trip_id=trip.id, interest_id=link.interest_id))
    for link in db.scalars(select(TripCity).where(TripCity.trip_id == source.id)):
        db.add(TripCity(trip_id=trip.id, city_id=link.city_id, position=link.position))
    days = list(db.scalars(select(TripDay).where(TripDay.trip_id == source.id).order_by(TripDay.day_number)))
    for day in days:
        new_day = TripDay(
            trip_id=trip.id, day_number=day.day_number, city_id=day.city_id, offer_id=day.offer_id, title=day.title
        )
        db.add(new_day)
        db.flush()
        for item in db.scalars(select(TripItem).where(TripItem.trip_day_id == day.id).order_by(TripItem.position)):
            fields = {f: getattr(item, f) for f in ITEM_FIELDS}
            if not include_notes:
                fields["note"] = None
            db.add(TripItem(trip_day_id=new_day.id, **fields))
    db.flush()
    recalculate_total(db, trip.id)
    return trip
