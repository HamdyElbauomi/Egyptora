"""AI piece: trip planner agent. Owner: Person 2.

Why: decides which places go on which day, in what order, and which hotel offer fits the budget.
Then: POST /trips/generate saves the returned plan into trip_days and trip_items.

plan_with_rules() below is the planner today, in every environment (AI_MOCK has no effect here): a simple,
predictable planner built only from the traveler's own choices (interests, cities, days, budget) and the real
places and hotel offers in those cities. An LLM agent can be added in front of it later; it must return the
same PlanOut shape and fall back to the rules when it fails.

How a day is built:
- Places that match the traveler's interests come first; more matches and longer visits (the big sights) win.
- Places near each other share a day, in the order with the least driving.
- Between two stops the plan leaves the estimated drive plus 15 minutes (30 minutes at least).
- A place more than 90 minutes from its city (Abu Simbel) gets a day of its own with the drive there and back.
  With one day in the city it is left out.
- The first day in the next city starts with the journey there, then the hotel, then what still fits.
- Lunch goes in when the day has stops on both sides of it. Visits end by 18:00 and the traveler leaves the hotel
  at 08:00 at the earliest, so the night is free for sleep; only a day trip or a very long journey starts sooner.
"""

from itertools import permutations

from fastapi import APIRouter
from pydantic import BaseModel

from app.ai.fallback import record_fallback
from app.modules.trips.travel import DRIVE_BACK_NOTE, MIN_GAP, Spot, city_leg, drive_note, gap_minutes, travel_minutes

router = APIRouter(prefix="/ai", tags=["AI (internal)"])

DAY_START_MIN = 9 * 60  # 09:00
DAY_END_MIN = 18 * 60  # last visit ends by 18:00
DEFAULT_VISIT_MIN = 90
LEAVE_HOTEL_MIN = 8 * 60  # not out of the hotel before 08:00
LUNCH_FROM, LUNCH_UNTIL, LUNCH_MIN = 12 * 60, 15 * 60, 60
SHORT_STOP_MIN = 45  # a visit this short joins the day that passes nearest to it
CHECK_IN_MIN = 45  # reaching a new city: bags and hotel before the first stop
FAR_MIN = 90  # further than this from the city (one way), a place is a day trip of its own
DAY_TRIP_START, DAY_TRIP_EARLIEST, DAY_TRIP_BACK_BY = 8 * 60, 5 * 60, 18 * 60
LONG_LEG_MIN, LONG_LEG_START = 8 * 60, 7 * 60  # a journey over 8 hours leaves at 07:00
TOO_LONG_LEG_MIN = 13 * 60  # over this the plan suggests a night on the way
ROUTE_LIMIT = 7  # up to this many stops the best order is found by trying them all


class CandidatePlace(BaseModel):
    place_id: int
    city_id: int
    name: str
    visit_minutes: int | None = None
    ticket_price: int | None = None
    interest_ids: list[int] = []
    lat: float | None = None
    lng: float | None = None

    @property
    def spot(self) -> Spot | None:
        return (self.lat, self.lng) if self.lat is not None and self.lng is not None else None


class CandidateCity(BaseModel):
    city_id: int
    name: str
    lat: float | None = None
    lng: float | None = None

    @property
    def spot(self) -> Spot | None:
        return (self.lat, self.lng) if self.lat is not None and self.lng is not None else None


class CandidateOffer(BaseModel):
    offer_id: int
    city_id: int
    hotel_name: str
    price_per_night: int
    trust_score: float | None = None


class PlanIn(BaseModel):
    days: int
    budget_level: str
    budget_total: int | None = None
    interest_ids: list[int]
    city_ids: list[int]
    cities: list[CandidateCity] = []  # where the cities are, for the journeys between them
    places: list[CandidatePlace]
    offers: list[CandidateOffer]  # per city, already ordered by how well they fit budget_level
    variant: int = 0  # 0 = first plan; regenerate sends another number to get a different version


class PlannedItem(BaseModel):
    place_id: int | None
    type: str = "visit"
    start_time: str | None = None  # "09:00"
    end_time: str | None = None
    note: str | None = None
    cost: int = 0


class PlannedDay(BaseModel):
    day_number: int
    city_id: int
    title: str
    offer_id: int | None
    items: list[PlannedItem]


class PlanOut(BaseModel):
    days: list[PlannedDay]


def hhmm(minutes: int) -> str:
    minutes = min(minutes, 23 * 60 + 59)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def split_days(days: int, city_ids: list[int]) -> list[int]:
    """Gives each city a block of consecutive days, in the order given. Extra days go to the first cities.
    7 days over [Cairo, Luxor, Aswan] -> Cairo x3, Luxor x2, Aswan x2."""
    if not city_ids:
        return []
    base, extra = divmod(days, len(city_ids))
    result: list[int] = []
    for i, city_id in enumerate(city_ids):
        result += [city_id] * (base + (1 if i < extra else 0))
    return result


def length_of(place: CandidatePlace) -> int:
    return place.visit_minutes or DEFAULT_VISIT_MIN


def hours_text(minutes: int) -> str:
    """235 -> "4 h", 45 -> "45 min" (to the half hour, as the screens write it)."""
    if minutes < 60:
        return f"{minutes} min"
    return f"{round(minutes / 30) / 2:g} h"


def match_key(place: CandidatePlace, wanted: set[int]) -> tuple[bool, int, int]:
    """Best match first. Places with a wanted interest come before the rest; among them each interest counts as much
    as an hour of visit, so a short stay in Luxor still has the Valley of the Kings."""
    matches = len(wanted & set(place.interest_ids))
    return bool(wanted) and matches == 0, -(matches * 60 + length_of(place)), place.place_id


def best_route(places: list[CandidatePlace]) -> list[CandidatePlace]:
    """The order with the least driving. Equal orders keep the given one (best match first)."""
    if len(places) < 3 or len(places) > ROUTE_LIMIT:
        return places
    return list(
        min(
            permutations(places),
            key=lambda r: sum(gap_minutes(a.spot, b.spot) for a, b in zip(r, r[1:], strict=False)),
        )
    )


def visit(place: CandidatePlace, start: int) -> PlannedItem:
    return PlannedItem(
        place_id=place.place_id,
        start_time=hhmm(start),
        end_time=hhmm(start + length_of(place)),
        cost=place.ticket_price or 0,
    )


def break_item(kind: str, note: str, start: int, minutes: int) -> PlannedItem:
    return PlannedItem(
        place_id=None,
        type=kind,
        start_time=hhmm(start),
        end_time=hhmm(start + minutes),
        note=note,
    )


def schedule(route: list[CandidatePlace], start: int, arrived: bool = False) -> tuple[list[PlannedItem], int]:
    """The day's items with their times, and when the last one ends. arrived = the traveler came from another city
    this morning, so lunch may come before the first stop."""
    items: list[PlannedItem] = []
    clock, previous, lunch = start, None, False
    for place in route:
        if not lunch and (previous or arrived) and LUNCH_FROM <= clock < LUNCH_UNTIL:
            items.append(break_item("meal", "Lunch break", clock, LUNCH_MIN))
            clock, lunch = clock + LUNCH_MIN, True
        if previous:
            clock += gap_minutes(previous.spot, place.spot)
        items.append(visit(place, clock))
        clock += length_of(place)
        previous = place
    return items, clock


def first_stop_at(route: list[CandidatePlace], hub: Spot | None) -> int:
    """09:00, or later when the first stop is over an hour from the city (no leaving the hotel before 08:00)."""
    drive = (travel_minutes(hub, route[0].spot) if route else None) or 0
    return max(DAY_START_MIN, -(-(LEAVE_HOTEL_MIN + drive) // 15) * 15)


class CityDay:
    """One day in a city while the plan is being made."""

    def __init__(self, hub: Spot | None, start: int | None = None):
        self.hub = hub
        self.arrival = start  # when sightseeing can start after the journey; None on other days
        self.route: list[CandidatePlace] = []
        self.trip_to: CandidatePlace | None = None  # a far place that takes the whole day

    def build(self, route: list[CandidatePlace]) -> tuple[list[PlannedItem], int]:
        if self.arrival is not None:
            return schedule(route, self.arrival, arrived=True)
        return schedule(route, first_stop_at(route, self.hub))

    def fits(self, route: list[CandidatePlace]) -> bool:
        # one very long visit still goes on a full day, never on a day that starts with a journey
        return self.build(route)[1] <= DAY_END_MIN or (len(route) == 1 and self.arrival is None)

    def try_add(self, place: CandidatePlace) -> bool:
        route = best_route(self.route + [place])
        if self.trip_to is not None or not self.fits(route):
            return False
        self.route = route
        return True


def day_trip(place: CandidatePlace, city: str, drive: int) -> list[PlannedItem]:
    """Drive there, visit, lunch, drive back. Leaves early enough to be back by 18:00, never before 05:00."""
    total = drive * 2 + length_of(place) + LUNCH_MIN
    start = max(DAY_TRIP_EARLIEST, min(DAY_TRIP_START, (DAY_TRIP_BACK_BY - total) // 15 * 15))
    arrive = start + drive
    leave = arrive + length_of(place) + LUNCH_MIN
    return [
        break_item("transport", f"{drive_note(place.name)} · about {hours_text(drive)}", start, drive),
        visit(place, arrive),
        break_item("meal", "Lunch break", leave - LUNCH_MIN, LUNCH_MIN),
        break_item("transport", f"{DRIVE_BACK_NOTE}{city} · about {hours_text(drive)}", leave, drive),
    ]


def join_neighbours(days: list[CityDay]) -> None:
    """Moves a short stop to the day that passes closest to it (the Colossi of Memnon to the West Bank day)."""

    def nearest(place: CandidatePlace, others: list[CandidatePlace]) -> int | None:
        drives = [travel_minutes(place.spot, o.spot) for o in others if o is not place]
        return min((d for d in drives if d is not None), default=None)

    for day in days:
        for place in list(day.route):
            here = nearest(place, day.route) if length_of(place) <= SHORT_STOP_MIN else None
            if here is None:  # a longer visit, the day's only stop, or no coordinates
                continue
            for other in days:
                there = nearest(place, other.route) if other is not day else None
                if there is not None and there < here and other.try_add(place):
                    day.route = best_route([p for p in day.route if p is not place])
                    break


def fill_city(days: list[CityDay], places: list[CandidatePlace], wanted: set[int]) -> None:
    """Puts a city's places (best match first) on its days."""
    rank = {p.place_id: n for n, p in enumerate(places)}
    hub = days[0].hub
    far = [p for p in places if (travel_minutes(hub, p.spot) or 0) > FAR_MIN]
    pool = [p for p in places if p not in far]
    # Day trips: the last days of the stay, and always one day left for the city itself
    free = [d for d in days[1:] if d.arrival is None]
    for place in far:
        if free and (not wanted or wanted & set(place.interest_ids)):
            free.pop().trip_to = place

    open_days = [d for d in days if d.trip_to is None]
    for index, day in enumerate(open_days):
        share = -(-len(pool) // (len(open_days) - index))
        # the best match left starts the day; its neighbours follow, places that match the interests first
        while pool and len(day.route) < share:
            seed = day.route[0] if day.route else None
            options = sorted(
                pool,
                key=lambda p: (
                    bool(wanted) and not wanted & set(p.interest_ids),
                    gap_minutes(seed.spot, p.spot) if seed else 0,
                    rank[p.place_id],
                ),
            )
            pick = next((p for p in options if day.try_add(p)), None)
            if pick is None:
                break
            pool.remove(pick)
    # what is left goes wherever it still fits, nearest day first
    for place in sorted(pool, key=lambda p: rank[p.place_id]):
        for day in sorted(
            open_days, key=lambda d: min((gap_minutes(p.spot, place.spot) for p in d.route), default=MIN_GAP)
        ):
            if day.try_add(place):
                break
    join_neighbours(open_days)
    # the best matches come first in the stay; the day of arrival keeps what fits after the journey
    full_days = [d for d in open_days if d.arrival is None]
    routes = sorted((d.route for d in full_days), key=lambda r: min((rank[p.place_id] for p in r), default=len(rank)))
    for day, route in zip(full_days, routes, strict=True):
        day.route = route


def journey(name: str, leg: tuple[int, str]) -> tuple[PlannedItem, int]:
    """The way from the last city, and when sightseeing can start in the new one."""
    minutes, mode = leg
    start = LONG_LEG_START if minutes > LONG_LEG_MIN else DAY_START_MIN
    how = "by plane, door to door" if mode == "plane" else "by road"
    advice = " · a long day, better with a night on the way" if minutes > TOO_LONG_LEG_MIN else ""
    note = f"Travel to {name} · about {hours_text(minutes)} {how}{advice}"
    item = break_item("transport", note, start, minutes)
    return item, start + minutes + CHECK_IN_MIN


def pick_offer(offers: list[CandidateOffer], nightly_allowance: float | None, variant: int) -> CandidateOffer | None:
    """The first offer that fits the money left per night; the cheapest when none fits."""
    if not offers:
        return None
    ordered = offers[variant % len(offers) :] + offers[: variant % len(offers)]
    if nightly_allowance is None:
        return ordered[0]
    fitting = [o for o in ordered if o.price_per_night <= nightly_allowance]
    return fitting[0] if fitting else min(offers, key=lambda o: o.price_per_night)


def plan_with_rules(body: PlanIn) -> PlanOut:
    wanted = set(body.interest_ids)
    day_cities = split_days(body.days, body.city_ids)
    cities = {c.city_id: c for c in body.cities}

    days: list[PlannedDay] = []
    previous: CandidateCity | None = None
    for city_id in dict.fromkeys(day_cities):
        city = cities.get(city_id) or CandidateCity(city_id=city_id, name="the city")
        leg = city_leg(previous.spot, city.spot) if previous else None
        way_in, ready = journey(city.name, leg) if leg else (None, None)

        # A variant rotates the list for a different plan.
        places = sorted(
            (p for p in body.places if p.city_id == city_id),
            key=lambda p: match_key(p, wanted),
        )
        if body.variant and places:
            shift = body.variant % len(places)
            places = places[shift:] + places[:shift]

        stay = [CityDay(city.spot, ready if n == 0 else None) for n in range(day_cities.count(city_id))]
        fill_city(stay, places, wanted)
        for n, day in enumerate(stay):
            if day.trip_to is not None:
                items = day_trip(day.trip_to, city.name, travel_minutes(city.spot, day.trip_to.spot) or 0)
            else:
                items = day.build(day.route)[0]
            if n == 0 and way_in is not None:
                rest = PlannedItem(
                    place_id=None, type="free_time", start_time=hhmm(ready or 0), note="Settle in and rest"
                )
                items = [way_in, *(items or [rest])]
            if not items:
                items = [PlannedItem(place_id=None, type="free_time", start_time="10:00", note="Free time to explore")]
            days.append(PlannedDay(day_number=len(days) + 1, city_id=city_id, title="", offer_id=None, items=items))
        previous = city

    # Hotels: keep the same hotel for the whole stay in a city.
    tickets = sum(i.cost for d in days for i in d.items)
    allowance = (body.budget_total - tickets) / body.days if body.budget_total else None
    for city_id in body.city_ids:
        offer = pick_offer([o for o in body.offers if o.city_id == city_id], allowance, body.variant)
        for day in days:
            if day.city_id == city_id:
                day.offer_id = offer.offer_id if offer else None
    return PlanOut(days=days)


def plan_trip(body: PlanIn) -> PlanOut:
    # TODO(Person 2): an LLM agent can go first here with the same candidates; keep the rules as its fallback.
    record_fallback(
        "trip planner", "rule-based planner", "no model planner yet",
        days=body.days, cities=len(body.city_ids), places=len(body.places), offers=len(body.offers),
    )  # fmt: skip
    return plan_with_rules(body)


@router.post("/plan", response_model=PlanOut, summary="Trip planner (AI)")
def plan_route(body: PlanIn) -> PlanOut:
    return plan_trip(body)
