"""Shared trip total calculation. Owner: Person 2.

Everyone who changes a trip calls recalculate_total(db, trip_id) after the change:
adding/removing items (Person 2), chat Keep/Undo (Person 3), choosing a hotel offer (Person 6).
"""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.offers.models import Offer
from app.modules.trips.models import Trip, TripDay, TripItem

PEOPLE_PER_ROOM = 2  # owner decision (BL-004): travelers share rooms of two


def rooms_for(travelers: int) -> int:
    """Rooms the group needs: one per two travelers, rounded up."""
    people = max(travelers, 1)
    return -(-people // PEOPLE_PER_ROOM)


def costs(items_per_person: int, room_nights: int, travelers: int) -> tuple[int, int]:
    """(group cost, cost per person). Items (tickets, meals) are priced per person; hotels per room per night.
    The per-person figure is the group cost shared equally, rounded up to a whole pound."""
    people = max(travelers, 1)
    group = items_per_person * people + room_nights * rooms_for(people)
    return group, -(-group // people)


def recalculate_total(db: Session, trip_id: int) -> int:
    """Sets trip.group_cost and trip.total_cost (per person, the figure budget_total is compared with).
    Returns the per-person cost."""
    db.flush()  # the session doesn't autoflush: make pending changes visible to the sums below
    items_cost = db.scalar(
        select(func.coalesce(func.sum(TripItem.cost), 0))
        .join(TripDay, TripItem.trip_day_id == TripDay.id)
        .where(TripDay.trip_id == trip_id)
    )
    # BL-006: a night chosen just now takes the offer's price; after that the trip keeps it, even if the company
    # changes its price (the trip shows the new price as a notice, and choosing the offer again takes it)
    db.execute(
        update(TripDay)
        .where(TripDay.trip_id == trip_id, TripDay.offer_id == Offer.id, TripDay.offer_price.is_(None))
        .values(offer_price=Offer.price_per_night)
        .execution_options(synchronize_session="fetch")
    )
    room_nights = db.scalar(
        select(func.coalesce(func.sum(TripDay.offer_price), 0)).where(
            TripDay.trip_id == trip_id, TripDay.offer_id.is_not(None)
        )
    )
    trip = db.get(Trip, trip_id)
    if trip is None:
        return 0
    trip.group_cost, trip.total_cost = costs(int(items_cost or 0), int(room_nights or 0), trip.travelers)
    db.add(trip)
    return trip.total_cost
