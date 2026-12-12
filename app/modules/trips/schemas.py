"""Request/response shapes for trips. Owner: Person 2."""

from datetime import date, datetime, time

from pydantic import BaseModel, Field, computed_field, model_validator

from app.core.limits import Text


class GenerateTripIn(BaseModel):
    interest_ids: list[int] = Field(min_length=1, max_length=20)
    budget_level: str = Field(pattern="^(low|mid|high)$")
    budget_total: int | None = Field(default=None, ge=0, description="Whole trip budget in EGP (optional)")
    days: int = Field(ge=1, le=21)
    start_date: date | None = None
    city_ids: list[int] = Field(default=[], max_length=21, description="Chosen cities in visiting order")
    suggest: bool = Field(default=False, description="true = let Egyptora pick cities (when city_ids is empty)")
    travelers: int = Field(default=1, ge=1, le=20, description="How many people travel. Costs stay per person.")

    @model_validator(mode="after")
    def cities_or_suggest(self):
        if not self.city_ids and not self.suggest:
            raise ValueError("Send city_ids or suggest=true")
        return self


class UpdateTripIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    start_date: date | None = None
    days: int | None = Field(default=None, ge=1, le=21)
    budget_total: int | None = Field(default=None, ge=0)
    travelers: int | None = Field(default=None, ge=1, le=20)


def _check_times(start: time | None, end: time | None) -> None:
    if start and end and end < start:
        raise ValueError("end_time must be after start_time")


class AddItemIn(BaseModel):
    place_id: int | None = None
    type: str = Field(default="visit", pattern="^(visit|meal|transport|free_time)$")
    start_time: time | None = Field(default=None, description="Empty = right after the day's last item")
    end_time: time | None = Field(default=None, description="Empty = start + the place's visit length")
    note: Text | None = None
    cost: int | None = Field(default=None, ge=0, description="Empty = the place's ticket price")

    @model_validator(mode="after")
    def check(self):
        if self.type == "visit" and self.place_id is None:
            raise ValueError("A visit needs a place_id")
        _check_times(self.start_time, self.end_time)
        return self


class UpdateItemIn(BaseModel):
    start_time: time | None = None
    end_time: time | None = None
    note: Text | None = None
    cost: int | None = Field(default=None, ge=0)


class ReorderIn(BaseModel):
    item_ids: list[int] = Field(max_length=100, description="Every item id of the day, in the new order")


class ChooseOfferIn(BaseModel):
    offer_id: int | None = Field(description="An offer from GET /hotels/{id}/offers, or null to remove the hotel")


# ---------- responses ----------


class TripItemOut(BaseModel):
    id: int
    place_id: int | None
    place_name: str | None
    place_image_url: str | None
    type: str
    start_time: time | None
    end_time: time | None
    note: str | None
    cost: int
    position: int
    travel_minutes: int | None = Field(
        default=None, description="Rough minutes by car from the day's previous stop; empty for the first stop"
    )


class DayHotelOut(BaseModel):
    offer_id: int
    hotel_id: int
    hotel_name: str
    stars: int | None
    company_id: int
    company_name: str
    room_type: str
    price_per_night: int = Field(description="The price when this night's offer was chosen; the trip counts this")
    current_price_per_night: int = Field(description="The offer's price now; differs when the company changed it")
    available: bool = Field(description="False when the offer is paused, expired or its company not approved")
    free_cancellation: bool
    breakfast_included: bool
    board: str
    airport_pickup: bool

    @computed_field  # type: ignore[prop-decorator]
    @property
    def price_changed(self) -> bool:
        """BL-006: the company changed the price since it was chosen (choose the offer again to take it)."""
        return self.current_price_per_night != self.price_per_night


class TripDayOut(BaseModel):
    id: int
    day_number: int
    date: date | None
    city_id: int
    city_name: str
    title: str | None
    hotel: DayHotelOut | None
    removed_offer: str | None = Field(
        default=None, description="The offer this night had, which its company deleted (BL-006); pick another hotel"
    )
    items: list[TripItemOut]
    day_cost: int  # items + tonight's hotel


class TripCityOut(BaseModel):
    id: int
    name: str


class TripOut(BaseModel):
    id: int
    title: str
    status: str
    start_date: date | None
    end_date: date | None
    days: int
    budget_level: str
    budget_total: int | None
    travelers: int
    total_cost: int = Field(description="Estimated cost per person, EGP: the group cost shared equally (BL-004)")
    group_cost: int = Field(
        description="Estimated cost for the whole group: tickets and extras per traveler, hotels per room per night"
    )
    rooms: int = Field(description="Rooms the hotel prices assume: one per two travelers")
    over_budget: bool
    interest_ids: list[int]
    cities: list[TripCityOut]
    itinerary: list[TripDayOut]
    created_at: datetime
    updated_at: datetime


class TripCardOut(BaseModel):
    id: int
    title: str
    status: str
    start_date: date | None
    days: int
    cities: list[str]
    travelers: int
    total_cost: int = Field(description="Per person, EGP")
    group_cost: int = Field(description="The whole group, EGP")
    budget_total: int | None
    created_at: datetime
