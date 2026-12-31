"""The planner's rules (app/ai/planner.py) on the real cities and places: distance, journeys, sleep and lunch."""

from itertools import pairwise, permutations

import pytest

from app.ai.planner import CandidateCity, CandidatePlace, PlanIn, plan_with_rules
from app.modules.catalog.seed import CITIES
from app.modules.places.seed import PLACES
from app.modules.trips.travel import city_leg, gap_minutes, road_minutes, travel_minutes
from tests.conftest import API
from tests.test_chat import say
from tests.test_trips import admin, generate, me, world  # noqa: F401

CITY_IDS = {row[0]: n for n, row in enumerate(CITIES, 1)}
CANDIDATE_CITIES = [CandidateCity(city_id=CITY_IDS[r[0]], name=r[0], lat=r[2], lng=r[3]) for r in CITIES]
INTERESTS = {name: n for n, name in enumerate(sorted({i for p in PLACES for i in p["interests"]}), 1)}
CANDIDATES = [
    CandidatePlace(
        place_id=n,
        city_id=CITY_IDS[p["city"]],
        name=p["name"],
        visit_minutes=p["visit_minutes"],
        lat=p["lat"],
        lng=p["lng"],
        interest_ids=[INTERESTS[i] for i in p["interests"]],
    )
    for n, p in enumerate(PLACES, 1)
]
BY_ID = {p.place_id: p for p in CANDIDATES}
SPOT = {c.name: c.spot for c in CANDIDATE_CITIES}


def plan(days: int, *cities: str, interests: tuple[str, ...] = (), variant: int = 0):
    return plan_with_rules(
        PlanIn(
            days=days,
            budget_level="mid",
            interest_ids=[INTERESTS[i] for i in interests],
            city_ids=[CITY_IDS[c] for c in cities],
            cities=CANDIDATE_CITIES,
            places=CANDIDATES,
            offers=[],
            variant=variant,
        )
    ).days


def names(day) -> list[str]:
    return [BY_ID[i.place_id].name for i in day.items if i.place_id]


def at(value: str) -> int:
    return int(value[:2]) * 60 + int(value[3:5])


def test_a_far_place_gets_a_day_of_its_own():
    days = plan(3, "Aswan")
    trip = next(d for d in days if "Abu Simbel Temples" in names(d))
    assert names(trip) == ["Abu Simbel Temples"]
    there, visit, lunch, back = trip.items
    assert (there.type, visit.type, lunch.type, back.type) == ("transport", "visit", "meal", "transport")
    assert at(there.end_time) - at(there.start_time) > 200
    assert at(there.start_time) >= 5 * 60 and at(back.end_time) <= 18 * 60
    assert "Abu Simbel Temples" not in names(plan(1, "Aswan")[0])  # no room for it in one day


def test_the_next_city_starts_with_the_journey():
    days = plan(5, "Luxor", "Hurghada")
    assert [d.city_id for d in days] == [CITY_IDS["Luxor"]] * 3 + [CITY_IDS["Hurghada"]] * 2
    way = days[3].items[0]
    assert way.type == "transport" and way.note == "Travel to Hurghada · about 4 h by road"
    first_visit = next(i for i in days[3].items if i.place_id)
    assert at(first_visit.start_time) >= at(way.end_time) + 45
    assert all(i.type != "transport" for d in days[:3] + days[4:] for i in d.items)


def test_a_whole_day_on_the_road_has_no_visits():
    arrival = plan(4, "Cairo & Giza", "Siwa Oasis")[2]
    assert [i.type for i in arrival.items] == ["transport", "free_time"]


def test_neighbours_share_a_day():
    days = [names(d) for d in plan(3, "Luxor")]
    west_bank = next(d for d in days if "Valley of the Kings" in d)
    assert {"Temple of Hatshepsut", "Colossi of Memnon"} <= set(west_bank)
    giza = next(names(d) for d in plan(3, "Cairo & Giza") if "Pyramids of Giza" in names(d))
    assert "Great Sphinx of Giza" in giza


def test_the_big_sights_survive_a_short_stay():
    placed = [
        n for d in plan(4, "Cairo & Giza", "Luxor", interests=("History & monuments", "Photography")) for n in names(d)
    ]
    assert {"Pyramids of Giza", "Egyptian Museum", "Karnak Temple Complex", "Valley of the Kings"} <= set(placed)


def test_every_plan_keeps_the_rules():
    """One and two cities, up to 7 days, several versions: no overlaps, enough time to drive, nights for sleep."""
    routes = [(c,) for c in CITY_IDS] + list(permutations(CITY_IDS, 2))
    for cities in routes:
        for days in range(len(cities), 8):
            for variant in (0, 3):
                result = plan(days, *cities, interests=("History & monuments",) if variant else (), variant=variant)
                where = (cities, days, variant)
                assert [d.day_number for d in result] == list(range(1, days + 1)), where
                placed = [i.place_id for d in result for i in d.items if i.place_id]
                assert len(placed) == len(set(placed)), where
                for day in result:
                    assert at(day.items[0].start_time) >= 5 * 60, where
                    for a, b in pairwise(day.items):
                        assert at(b.start_time) >= at(a.end_time), where
                    stops = [i for i in day.items if i.place_id]
                    assert all(at(i.end_time) <= 18 * 60 for i in stops), where
                    for a, b in pairwise(stops):
                        drive = travel_minutes(BY_ID[a.place_id].spot, BY_ID[b.place_id].spot)
                        assert at(b.start_time) - at(a.end_time) >= drive, where


def test_city_legs():
    assert city_leg(SPOT["Luxor"], SPOT["Aswan"]) == (180, "road")
    assert city_leg(SPOT["Cairo & Giza"], SPOT["Luxor"])[1] == "plane"
    assert city_leg(SPOT["Cairo & Giza"], SPOT["Siwa Oasis"])[1] == "road"  # no airport near Siwa
    # Sharm is close to Hurghada in a straight line, but the road goes around the Gulf of Suez
    assert road_minutes(SPOT["Hurghada"], SPOT["Sharm El-Sheikh"]) > 8 * 60
    assert city_leg(None, SPOT["Luxor"]) is None


@pytest.mark.parametrize(("a", "b", "gap"), [(None, None, 30), ((30.0, 31.0), (30.0, 31.0), 30)])
def test_gap_is_never_under_half_an_hour(a, b, gap):
    assert gap_minutes(a, b) == gap


# ---------- through the API ----------


def give_coordinates(client, admin, world):  # noqa: F811
    """City A in Aswan with one place as far as Abu Simbel, city B in Luxor."""
    spots = {"a1": (24.025, 32.884), "a2": (24.076, 32.896), "a3": (24.087, 32.887), "a4": (22.337, 31.626)}
    for key, (lat, lng) in {**spots, "b1": (25.72, 32.66), "b2": (25.70, 32.64)}.items():
        client.patch(f"{API}/admin/places/{world[key]}", json={"lat": lat, "lng": lng}, headers=admin)
    for key, (lat, lng) in {"A": (24.0889, 32.8998), "B": (25.6872, 32.6396)}.items():
        res = client.patch(f"{API}/admin/cities/{world[key]}", json={"lat": lat, "lng": lng}, headers=admin)
        assert res.status_code == 200, res.text


def test_api_plan_has_the_day_trip_and_the_journey(client, me, admin, world):  # noqa: F811
    give_coordinates(client, admin, world)
    trip = generate(client, me, world)
    first, far, luxor = trip["itinerary"]
    assert world["a4"] not in [i["place_id"] for i in first["items"]]
    assert [i["type"] for i in far["items"]] == ["transport", "visit", "meal", "transport"]
    assert luxor["items"][0]["note"].startswith(f"Travel to Beta {world['tag']}")

    # Removing the far place takes the drives there and back with it
    item = next(i for i in far["items"] if i["place_id"] == world["a4"])
    assert client.delete(f"{API}/trip-items/{item['id']}", headers=me).status_code == 204
    after = client.get(f"{API}/trips/{trip['id']}", headers=me).json()
    assert [i["type"] for i in after["itinerary"][1]["items"]] == ["meal"]


def test_chat_removes_the_drives_too(client, me, admin, world):  # noqa: F811
    give_coordinates(client, admin, world)
    trip = generate(client, me, world)
    change = say(client, me, trip["id"], f"remove Temple Four {world['tag']}")["change"]
    kept = client.post(f"{API}/trip-changes/{change['id']}/keep", headers=me)
    assert kept.status_code == 200, kept.text
    assert "transport" not in [i["type"] for i in kept.json()["trip"]["itinerary"][1]["items"]]


def test_reorder_leaves_time_to_drive(client, me, admin, world):  # noqa: F811
    trip = generate(client, me, world, city_ids=[world["B"]], days=1)
    day = trip["itinerary"][0]
    client.patch(f"{API}/admin/places/{world['b1']}", json={"lat": 25.0, "lng": 32.0}, headers=admin)
    client.patch(f"{API}/admin/places/{world['b2']}", json={"lat": 25.2, "lng": 32.0}, headers=admin)
    ids = [i["id"] for i in day["items"]]
    url = f"{API}/trips/{trip['id']}/days/{day['id']}/order"
    items = client.put(url, json={"item_ids": ids[::-1]}, headers=me).json()["itinerary"][0]["items"]
    stops = [i for i in items if i["place_id"]]
    assert at(stops[1]["start_time"]) - at(stops[0]["end_time"]) >= stops[1]["travel_minutes"] > 30
