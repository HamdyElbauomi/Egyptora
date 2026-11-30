"""Request/response shapes for the landing page and the admin's ready-made trips."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.core.limits import Url
from app.modules.companies.schemas import CompanyPublicOut
from app.modules.offers.schemas import Board

BudgetLevel = Literal["low", "mid", "high"]


class TemplateIn(BaseModel):
    title: str = Field(min_length=2, max_length=120, examples=["Classic Egypt"])
    summary: str = Field(min_length=2, max_length=400, examples=["Pyramids, temples and a felucca on the Nile."])
    days: int = Field(ge=1, le=30, examples=[9])
    budget_level: BudgetLevel = "mid"
    city_ids: list[int] = Field(min_length=1, max_length=6, description="In visiting order")
    interest_ids: list[int] = Field(default_factory=list, max_length=8)
    image_url: Url | None = None
    position: int = Field(default=0, description="Lower shows first")
    is_active: bool = True


class TemplateUpdateIn(BaseModel):
    """Only the fields you send are changed. city_ids and interest_ids replace the whole list."""

    title: str | None = Field(default=None, min_length=2, max_length=120)
    summary: str | None = Field(default=None, min_length=2, max_length=400)
    days: int | None = Field(default=None, ge=1, le=30)
    budget_level: BudgetLevel | None = None
    city_ids: list[int] | None = Field(default=None, min_length=1, max_length=6)
    interest_ids: list[int] | None = Field(default=None, max_length=8)
    image_url: Url | None = None
    position: int | None = None
    is_active: bool | None = None


class NamedRef(BaseModel):
    id: int
    name: str


class TemplateOut(BaseModel):
    id: int
    title: str
    summary: str
    days: int
    budget_level: BudgetLevel
    cities: list[NamedRef] = Field(description="In visiting order")
    interests: list[NamedRef]
    image_url: str | None
    position: int
    is_active: bool
    created_at: datetime


class FeaturedOfferOut(BaseModel):
    """The offer of the week: where comparing companies saves the most right now."""

    offer_id: int
    hotel_id: int
    hotel_name: str
    hotel_stars: int | None
    hotel_image_url: str | None
    city_name: str
    room_type: str
    price_per_night: int
    board: Board
    free_cancellation: bool
    airport_pickup: bool
    company: CompanyPublicOut
    is_best_value: bool = Field(description="Best mix of price, trust and cancellation among this room's offers")
    offers_count: int = Field(description="Live offers for this hotel and room type")
    highest_price: int = Field(description="The most expensive live offer for the same room")
    saving_per_night: int = Field(description="highest_price minus this offer's price; 0 when it is the only one")


class LandingStats(BaseModel):
    verified_companies: int
    hotels_with_offers: int
    places: int
    cities: int


class LandingOut(BaseModel):
    ready_trips: list[TemplateOut] = Field(description="Active ready-made trips, in the admin's order")
    featured_offer: FeaturedOfferOut | None = Field(description="Null when no company has a live offer yet")
    stats: LandingStats
