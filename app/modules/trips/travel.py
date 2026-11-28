"""Rough travel time between two stops, for the "25 min by car" line between them.

Straight-line distance times a road factor, at city speed for short hops and road speed for long ones.
It is a hint for the traveler, not a route: no traffic, ferries or train times.
"""

from math import asin, cos, radians, sin, sqrt

ROAD_FACTOR = 1.3  # roads are longer than the straight line
CITY_KMH = 25
ROAD_KMH = 75
CITY_LIMIT_KM = 30


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance (haversine)."""
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))


def travel_minutes(a: tuple[float, float] | None, b: tuple[float, float] | None) -> int | None:
    """Minutes by car from a to b, rounded to 5 (at least 5). None when either place has no coordinates."""
    if a is None or b is None:
        return None
    road_km = distance_km(*a, *b) * ROAD_FACTOR
    speed = CITY_KMH if road_km <= CITY_LIMIT_KM else ROAD_KMH
    minutes = road_km / speed * 60
    return max(5, int(round(minutes / 5)) * 5)
