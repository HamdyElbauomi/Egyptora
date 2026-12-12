"""Feature T0 · Landing page content (public)."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.cache import cache_control, cached
from app.core.database import get_db
from app.modules.landing.schemas import LandingOut
from app.modules.landing.service import featured_offer, landing_stats, list_templates

router = APIRouter(tags=["T0 · Landing page"])


@router.get("/landing", response_model=LandingOut)
def landing(response: Response, db: Session = Depends(get_db)) -> LandingOut:
    """Why: the landing page shows real content instead of fixed text. Public, no login.
    - ready_trips: the admin's ready-made trips. "Use this plan" fills the planner with their cities, days,
      budget and interests (the draft is kept in the browser, nothing is saved here).
    - featured_offer: the offer of the week, the room where comparing companies saves the most per night
      (see landing/service.py). Null until a company has a live offer.
    - stats: numbers for the trust strip.
    Then: GET /hotels/{hotel_id}/offers for the featured room's other offers.
    Cached for a minute (PERF-001): the first screen of every visit."""
    response.headers["Cache-Control"] = cache_control()
    return cached(
        "landing",
        lambda: LandingOut(
            ready_trips=list_templates(db, active_only=True), featured_offer=featured_offer(db), stats=landing_stats(db)
        ),
    )
