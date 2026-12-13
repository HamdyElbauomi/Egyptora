"""Feature T10 · Summary, save and share. Owner: Person 3."""

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.database import get_db
from app.core.deps import require_role
from app.modules.accounts.models import User
from app.modules.sharing.copy import copy_trip
from app.modules.sharing.schemas import SharedTripOut, ShareIn, ShareOut, SummaryOut
from app.modules.sharing.service import build_summary
from app.modules.trips.models import Trip
from app.modules.trips.schemas import TripOut
from app.modules.trips.service import get_own_trip, to_trip_out, touch

router = APIRouter(tags=["T10 · Summary and share"])
traveler = require_role("traveler")


@router.get("/trips/{trip_id}/summary", response_model=SummaryOut)
def trip_summary(trip_id: int, user: User = Depends(traveler), db: Session = Depends(get_db)) -> SummaryOut:
    """Why: before saving, the traveler wants to see where the money goes.
    Gives the total split into hotels, tickets and other costs, the same split per city and per day,
    the hotels to book (nights grouped per offer), and how much budget is left (negative = over budget).
    Then: Summary screen, with Save and Share buttons."""
    trip = get_own_trip(db, user, trip_id)
    return build_summary(trip, to_trip_out(db, trip))


@router.post("/trips/{trip_id}/save", response_model=TripOut)
def save_trip(trip_id: int, user: User = Depends(traveler), db: Session = Depends(get_db)) -> TripOut:
    """Why: marks the trip as final instead of a draft. Saving twice is fine.
    The trip can still be edited after saving.
    Then: the trip shows as saved in GET /trips."""
    trip = get_own_trip(db, user, trip_id)
    trip.status = "saved"
    touch(trip)
    db.commit()
    return to_trip_out(db, trip)


@router.post("/trips/{trip_id}/share", response_model=ShareOut)
def share_trip(
    trip_id: int, body: ShareIn | None = None, user: User = Depends(traveler), db: Session = Depends(get_db)
) -> ShareOut:
    """Why: travelers plan with family and friends.
    Creates a secret link token, or returns the existing one (sharing twice gives the same link) with the new
    settings. Anyone with the link sees the trip read-only, with its latest changes.
    SEC-016: the stops' private notes are left out unless include_notes; expires_in_days makes the link stop
    working by itself (empty = until you stop sharing).
    Then: the front end shows {its own address}{share_path}, which calls GET /shared/{token}."""
    body = body or ShareIn()
    trip = get_own_trip(db, user, trip_id)
    if trip.share_token is None:
        trip.share_token = secrets.token_urlsafe(16)
    trip.share_include_notes = body.include_notes
    trip.share_expires_at = clock.now() + timedelta(days=body.expires_in_days) if body.expires_in_days else None
    db.commit()
    return ShareOut(
        share_token=trip.share_token,
        share_path=f"/shared/{trip.share_token}",
        include_notes=trip.share_include_notes,
        expires_at=trip.share_expires_at,
    )


@router.delete("/trips/{trip_id}/share", status_code=204)
def unshare_trip(trip_id: int, user: User = Depends(traveler), db: Session = Depends(get_db)) -> Response:
    """Why: stop a link that was shared by mistake.
    The old link stops working at once. Sharing again later gives a new link."""
    trip = get_own_trip(db, user, trip_id)
    trip.share_token, trip.share_include_notes, trip.share_expires_at = None, False, None
    db.commit()
    return Response(status_code=204)


@router.get("/shared/{token}", response_model=SharedTripOut)
def shared_trip(token: str, db: Session = Depends(get_db)) -> SharedTripOut:
    """Why: people without an account open the shared link. No login.
    Read-only: the plan, hotels and total, without the owner's budget or account details.
    Then: they can sign up and build their own trip."""
    trip = shared_or_404(db, token)
    full = to_trip_out(db, trip)
    return SharedTripOut(
        title=full.title,
        start_date=full.start_date,
        end_date=full.end_date,
        days=full.days,
        travelers=full.travelers,
        cities=full.cities,
        total_cost=full.total_cost,
        itinerary=full.itinerary if trip.share_include_notes else without_notes(full.itinerary),
        updated_at=full.updated_at,
    )


def shared_or_404(db: Session, token: str) -> Trip:
    trip = db.scalar(select(Trip).where(Trip.share_token == token))
    if trip is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This link is not valid or was turned off")
    if trip.share_expires_at is not None and trip.share_expires_at <= clock.now():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This link has expired")
    return trip


def without_notes(days: list) -> list:
    """SEC-016: the stops' notes are the owner's own unless they chose to share them."""
    return [d.model_copy(update={"items": [i.model_copy(update={"note": None}) for i in d.items]}) for d in days]


@router.post("/shared/{token}/copy", response_model=TripOut, status_code=201)
def copy_shared_trip(token: str, user: User = Depends(traveler), db: Session = Depends(get_db)) -> TripOut:
    """Why: a friend shared a trip and the traveler wants it as a starting point ("Copy to my trips").
    Makes a draft in the traveler's account with the same days, stops and hotels. The original is not touched,
    and the copy has no share link of its own.
    Then: open GET /trips/{id} of the copy and change it like any other trip."""
    source = shared_or_404(db, token)
    trip = copy_trip(db, source, user, include_notes=source.share_include_notes)
    db.commit()
    db.refresh(trip)
    return to_trip_out(db, trip)
