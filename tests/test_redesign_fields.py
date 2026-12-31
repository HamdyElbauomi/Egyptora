"""Fields the redesigned screens need: travelers, copying a shared trip, company city,
offer board + airport pickup, and the travel time between stops."""

from app.modules.trips.travel import travel_minutes
from tests.conftest import API, auth_header
from tests.test_offers import PDF, company, hotel, offer  # pytest fixtures and helper
from tests.test_trips import admin, generate, me, uid, world  # pytest fixtures

CAIRO_MUSEUM = (30.0478, 31.2336)
GIZA_PYRAMIDS = (29.9792, 31.1342)
LUXOR_TEMPLE = (25.6995, 32.6391)


# ---------- travel time ----------


def test_travel_minutes_is_a_rough_car_estimate():
    assert travel_minutes(CAIRO_MUSEUM, CAIRO_MUSEUM) == 5  # never less than 5
    across_cairo = travel_minutes(CAIRO_MUSEUM, GIZA_PYRAMIDS)
    assert 25 <= across_cairo <= 50 and across_cairo % 5 == 0
    assert travel_minutes(CAIRO_MUSEUM, LUXOR_TEMPLE) > 6 * 60  # long hops use road speed
    assert travel_minutes(None, GIZA_PYRAMIDS) is None


def test_trip_items_carry_travel_time_from_the_previous_stop(client, me, world, admin):
    trip = generate(client, me, world)
    day = trip["itinerary"][0]
    assert day["items"][0]["travel_minutes"] is None  # first stop of the day
    # places in the test world have no coordinates yet
    assert all(i["travel_minutes"] is None for i in day["items"])

    for n, item in enumerate(i for i in day["items"] if i["place_id"]):
        lat, lng = (CAIRO_MUSEUM, GIZA_PYRAMIDS)[n % 2]
        res = client.patch(f"{API}/admin/places/{item['place_id']}", json={"lat": lat, "lng": lng}, headers=admin)
        assert res.status_code == 200, res.text
    items = client.get(f"{API}/trips/{trip['id']}", headers=me).json()["itinerary"][0]["items"]
    assert items[0]["travel_minutes"] is None
    stops = [i for i in items[1:] if i["place_id"]]
    assert stops and all(i["travel_minutes"] == travel_minutes(CAIRO_MUSEUM, GIZA_PYRAMIDS) for i in stops)


# ---------- travelers ----------


def test_travelers_default_set_and_change(client, me, world):
    assert generate(client, me, world)["travelers"] == 1
    trip = generate(client, me, world, travelers=3)
    assert trip["travelers"] == 3
    card = next(c for c in client.get(f"{API}/trips", headers=me).json() if c["id"] == trip["id"])
    assert card["travelers"] == 3

    changed = client.patch(f"{API}/trips/{trip['id']}", json={"travelers": 4}, headers=me)
    assert changed.status_code == 200 and changed.json()["travelers"] == 4
    assert client.patch(f"{API}/trips/{trip['id']}", json={"travelers": None}, headers=me).status_code == 422
    assert client.patch(f"{API}/trips/{trip['id']}", json={"travelers": 0}, headers=me).status_code == 422
    body = {"interest_ids": [world["history"]], "budget_level": "low", "days": 2, "suggest": True, "travelers": 21}
    assert client.post(f"{API}/trips/generate", json=body, headers=me).status_code == 422


# ---------- copy a shared trip ----------


def test_copy_shared_trip_makes_an_independent_draft(client, me, world):
    original = generate(client, me, world, travelers=2, budget_total=9000)
    client.post(f"{API}/trips/{original['id']}/save", headers=me)
    token = client.post(f"{API}/trips/{original['id']}/share", headers=me).json()["share_token"]

    friend = auth_header(client, f"copy-friend-{uid()}@test.dev")
    res = client.post(f"{API}/shared/{token}/copy", headers=friend)
    assert res.status_code == 201, res.text
    copy = res.json()
    assert copy["id"] != original["id"] and copy["status"] == "draft"
    assert (
        copy["title"] == original["title"] and copy["travelers"] == 2 and copy["total_cost"] == original["total_cost"]
    )
    assert [d["city_id"] for d in copy["itinerary"]] == [d["city_id"] for d in original["itinerary"]]
    assert [[i["place_id"] for i in d["items"]] for d in copy["itinerary"]] == [
        [i["place_id"] for i in d["items"]] for d in original["itinerary"]
    ]
    assert [d["hotel"] and d["hotel"]["offer_id"] for d in copy["itinerary"]] == [
        d["hotel"] and d["hotel"]["offer_id"] for d in original["itinerary"]
    ]
    assert client.get(f"{API}/trips/{copy['id']}/summary", headers=friend).json()["is_shared"] is False

    # editing the copy leaves the original alone
    client.patch(f"{API}/trips/{copy['id']}", json={"title": "Our version"}, headers=friend)
    assert client.get(f"{API}/trips/{original['id']}", headers=me).json()["title"] == original["title"]
    assert client.get(f"{API}/trips/{copy['id']}", headers=me).status_code == 404


def test_copy_needs_a_live_link_and_a_traveler(client, me, world):
    trip = generate(client, me, world)
    token = client.post(f"{API}/trips/{trip['id']}/share", headers=me).json()["share_token"]
    assert client.post(f"{API}/shared/{token}/copy").status_code == 401
    client.delete(f"{API}/trips/{trip['id']}/share", headers=me)
    assert client.post(f"{API}/shared/{token}/copy", headers=me).status_code == 404


# ---------- company city ----------


def test_company_city_at_sign_up_and_in_profile(client):
    form = {
        "owner_name": "Owner",
        "email": f"city-{uid()}@offers.dev",
        "password": "password123",
        "company_name": f"Aswan Sails {uid()}",
        "license_no": "ETA-9",
        "accept_terms": "true",
        "city": " Aswan ",
    }
    res = client.post(f"{API}/company/register", data=form, files={"license_file": ("l.pdf", PDF, "application/pdf")})
    assert res.status_code == 201, res.text
    assert res.json()["company"]["city"] == "Aswan"
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    updated = client.patch(f"{API}/company/me", json={"city": "Luxor"}, headers=headers)
    assert updated.status_code == 200 and updated.json()["city"] == "Luxor"


# ---------- offer board ----------


def test_board_and_breakfast_stay_in_step(client, hotel, company):
    h = hotel(f"Board Hotel {uid()}")
    headers, _ = company(f"Board Co {uid()}")

    plain = offer(client, headers, h["id"], 1000)
    assert plain["board"] == "room_only" and plain["breakfast_included"] is False and plain["airport_pickup"] is False

    with_breakfast = offer(client, headers, h["id"], 1100, room_type="Twin", breakfast_included=True)
    assert with_breakfast["board"] == "breakfast"

    half = offer(client, headers, h["id"], 1500, room_type="Suite", board="half_board", airport_pickup=True)
    assert half["board"] == "half_board" and half["breakfast_included"] is True and half["airport_pickup"] is True

    path = f"{API}/company/offers/{half['id']}"
    # breakfast on keeps half board; breakfast off means room only
    assert client.patch(path, json={"breakfast_included": True}, headers=headers).json()["board"] == "half_board"
    off = client.patch(path, json={"breakfast_included": False}, headers=headers).json()
    assert off["board"] == "room_only" and off["breakfast_included"] is False
    on = client.patch(path, json={"breakfast_included": True}, headers=headers).json()
    assert on["board"] == "breakfast"
    allin = client.patch(path, json={"board": "all_inclusive"}, headers=headers).json()
    assert allin["board"] == "all_inclusive" and allin["breakfast_included"] is True
    assert client.patch(path, json={"board": "full"}, headers=headers).status_code == 422
    assert client.patch(path, json={"board": None}, headers=headers).status_code == 400

    public = client.get(f"{API}/hotels/{h['id']}/offers").json()["offers"]
    suite = next(o for o in public if o["room_type"] == "Suite")
    assert suite["board"] == "all_inclusive" and suite["airport_pickup"] is True
