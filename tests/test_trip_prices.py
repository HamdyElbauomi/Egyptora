"""BL-006: a trip keeps the hotel price it was planned with, and says so when the offer changes or disappears."""

from tests.conftest import API
from tests.test_trips import admin, generate, me, world  # noqa: F401  pytest fixtures and helper


def night(trip, n=0):
    return trip["itinerary"][n]


def choose(client, me, trip, day, offer_id):  # noqa: F811
    url = f"{API}/trips/{trip['id']}/days/{day['id']}/offer"
    res = client.put(url, json={"offer_id": offer_id}, headers=me)
    assert res.status_code == 200, res.text
    return res.json()


def reload(client, me, trip):  # noqa: F811
    return client.get(f"{API}/trips/{trip['id']}", headers=me).json()


def test_a_price_change_does_not_move_the_trip_but_shows(client, me, world):  # noqa: F811
    trip = generate(client, me, world)
    trip = choose(client, me, trip, night(trip), world["offer_a_other"])  # 1100 a night
    before = trip["total_cost"]
    res = client.patch(
        f"{API}/company/offers/{world['offer_a_other']}", json={"price_per_night": 1500}, headers=world["co2"]
    )
    assert res.status_code == 200, res.text

    now = reload(client, me, trip)
    hotel = night(now)["hotel"]
    assert now["total_cost"] == before  # the saved trip didn't move
    assert (hotel["price_per_night"], hotel["current_price_per_night"], hotel["price_changed"]) == (1100, 1500, True)

    again = choose(client, me, now, night(now), world["offer_a_other"])  # choosing it again takes the new price
    hotel = night(again)["hotel"]
    assert (hotel["price_per_night"], hotel["price_changed"]) == (1500, False)
    assert again["total_cost"] == before + 400


def test_a_deleted_offer_is_named_on_the_night(client, me, world):  # noqa: F811
    trip = generate(client, me, world)
    trip = choose(client, me, trip, night(trip), world["offer_a_other"])
    with_hotel = trip["total_cost"]
    assert client.delete(f"{API}/company/offers/{world['offer_a_other']}", headers=world["co2"]).status_code == 204

    now = reload(client, me, trip)
    day = night(now)
    assert day["hotel"] is None and now["total_cost"] == with_hotel - 1100  # recalculated, not silently stale
    assert day["removed_offer"].startswith(f"Alpha Inn {world['tag']}, ") and "Trip Co Two" in day["removed_offer"]

    picked = choose(client, me, now, day, world["offer_a_cheap"])
    assert night(picked)["removed_offer"] is None and night(picked)["hotel"]["price_per_night"] == 1000


def test_a_paused_offer_shows_as_unavailable(client, me, world):  # noqa: F811
    trip = generate(client, me, world)
    trip = choose(client, me, trip, night(trip), world["offer_a5"])
    client.post(f"{API}/company/offers/{world['offer_a5']}/pause", headers=world["co1"])
    hotel = night(reload(client, me, trip))["hotel"]
    assert hotel["available"] is False and hotel["price_per_night"] == 4000  # still there, flagged


def test_another_offer_chosen_by_the_chat_takes_its_own_price(client, me, world, db):  # noqa: F811
    """The listener: any code that sets a night's offer (chat Keep, regenerate) drops the old snapshot."""
    from app.modules.trips.models import TripDay
    from app.modules.trips.totals import recalculate_total

    trip = generate(client, me, world)
    trip = choose(client, me, trip, night(trip), world["offer_a_other"])
    client.patch(f"{API}/company/offers/{world['offer_a_cheap']}", json={"price_per_night": 900}, headers=world["co1"])
    day = db.get(TripDay, night(trip)["id"])
    assert day.offer_price == 1100
    day.offer_id = world["offer_a_cheap"]  # what the chat does on Keep
    assert day.offer_price is None
    recalculate_total(db, trip["id"])
    db.commit()
    assert night(reload(client, me, trip))["hotel"]["price_per_night"] == 900
