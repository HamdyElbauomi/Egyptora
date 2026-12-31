"""Rough travel times: between two stops of a day, and between two cities.

Between stops: straight-line distance times a road factor, at city speed for short hops and road speed for long
ones. Between cities: the same by road, or by plane when the road takes more than FLY_OVER_MIN. The planner uses
both to build the days, and the screens show them. They are estimates: no traffic, ferries or timetables.
"""

from math import asin, cos, radians, sin, sqrt

ROAD_FACTOR = 1.3  # roads are longer than the straight line
CITY_KMH = 25
ROAD_KMH = 75
CITY_LIMIT_KM = 30
MIN_GAP = 30  # always at least this long between two stops
GETTING_IN_OUT = 15  # leaving one place and entering the next, on top of the drive

FLY_OVER_MIN = 300  # by road up to 5 hours; a plane beyond that, when both cities are near an airport
AIRPORT_WITHIN_MIN = 210  # how far (by road) an airport may be to count as the city's
AIRPORT_MIN = 150  # check-in before the flight and getting out after it
CONNECTION_MIN = 90  # changing planes in Cairo
PLANE_KMH = 700
CAIRO_AIRPORT = (30.1219, 31.4056)
AIRPORTS = [
    CAIRO_AIRPORT,
    (25.6710, 32.7066),  # Luxor
    (23.9644, 32.8200),  # Aswan
    (27.1783, 33.7994),  # Hurghada
    (27.9773, 34.3950),  # Sharm El-Sheikh
]
SUEZ_TUNNEL = (30.0860, 32.5750)  # the road between Sinai and the rest of Egypt goes around the Gulf of Suez

Spot = tuple[float, float]


def drive_note(place: str) -> str:
    """How the planner writes the drive of a day trip. Removing the place also removes the drives (is_drive_for)."""
    return f"Drive to {place}"


DRIVE_BACK_NOTE = "Drive back to "


def is_drive_for(place: str, notes: list[str | None]) -> list[bool]:
    """Which of a day's transport notes belong to the day trip to `place` (there and back); none on other days."""
    there = [bool(n and n.startswith(drive_note(place))) for n in notes]
    if not any(there):
        return [False] * len(notes)
    return [t or bool(n and n.startswith(DRIVE_BACK_NOTE)) for t, n in zip(there, notes, strict=True)]


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance (haversine)."""
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))


def travel_minutes(a: Spot | None, b: Spot | None) -> int | None:
    """Minutes by car from a to b, rounded to 5 (at least 5). None when either place has no coordinates."""
    if a is None or b is None:
        return None
    road_km = distance_km(*a, *b) * ROAD_FACTOR
    speed = CITY_KMH if road_km <= CITY_LIMIT_KM else ROAD_KMH
    minutes = road_km / speed * 60
    return max(5, int(round(minutes / 5)) * 5)


def gap_minutes(a: Spot | None, b: Spot | None) -> int:
    """Time to leave between two stops: the drive plus getting in and out, never under MIN_GAP."""
    drive = travel_minutes(a, b)
    return MIN_GAP if drive is None else max(MIN_GAP, drive + GETTING_IN_OUT)


def in_sinai(spot: Spot) -> bool:
    lat, lng = spot
    return lat > 27.6 and lng > 32.6 + max(0.0, 29.95 - lat) * 0.6


def road_minutes(a: Spot, b: Spot) -> float:
    if in_sinai(a) != in_sinai(b):
        km = distance_km(*a, *SUEZ_TUNNEL) + distance_km(*SUEZ_TUNNEL, *b)
    else:
        km = distance_km(*a, *b)
    return km * ROAD_FACTOR / ROAD_KMH * 60


def flight_minutes(a: Spot, b: Spot) -> float | None:
    """Door to door. Cities other than Cairo are joined through Cairo. None when either has no airport near it."""
    ends = []
    for city in (a, b):
        airport = min(AIRPORTS, key=lambda p: road_minutes(city, p))
        drive = road_minutes(city, airport)
        if drive > AIRPORT_WITHIN_MIN:
            return None
        ends.append((airport, drive))
    (from_airport, out), (to_airport, back) = ends
    if from_airport == to_airport:
        return None
    stops = [from_airport, to_airport]
    if CAIRO_AIRPORT not in stops:
        stops.insert(1, CAIRO_AIRPORT)
    air = sum(30 + distance_km(*x, *y) / PLANE_KMH * 60 for x, y in zip(stops, stops[1:], strict=False))
    return out + AIRPORT_MIN + air + CONNECTION_MIN * (len(stops) - 2) + back


def city_leg(a: Spot | None, b: Spot | None) -> tuple[int, str] | None:
    """(minutes, "road" or "plane") from one city to the next, rounded to 15. None without coordinates."""
    if a is None or b is None:
        return None
    minutes, mode = road_minutes(a, b), "road"
    if minutes > FLY_OVER_MIN:
        by_plane = flight_minutes(a, b)
        if by_plane is not None and by_plane < minutes:
            minutes, mode = by_plane, "plane"
    return max(15, int(round(minutes / 15)) * 15), mode
