"""BL-004: the trip cost is the group's cost shared per person, with travelers sharing rooms of two."""

import pytest

from app.modules.trips.totals import costs, rooms_for
from tests.conftest import API
from tests.test_trips import admin, generate, me, world  # noqa: F401  pytest fixtures and helper


@pytest.mark.parametrize(("travelers", "rooms"), [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (0, 1)])
def test_rooms_of_two(travelers, rooms):
    assert rooms_for(travelers) == rooms


@pytest.mark.parametrize(
    ("travelers", "group", "each"),
    [
        (1, 500 + 2000, 2500),  # one person, one room
        (2, 2 * 500 + 2000, 1500),  # two share a room: half the room each
        (3, 3 * 500 + 2 * 2000, 1834),  # two rooms for three; 5500 / 3 rounded up
        (4, 4 * 500 + 2 * 2000, 1500),
    ],
)
def test_group_cost_and_share(travelers, group, each):
    """500 EGP of tickets per person, one night in a 2000 EGP room."""
    assert costs(500, 2000, travelers) == (group, each)


def test_changing_travelers_changes_the_cost(client, me, world):  # noqa: F811
    """SC-022: from 1 to 2 travelers the room is shared, so the cost per person falls."""
    trip = generate(client, me, world)
    nights = sum(d["hotel"]["price_per_night"] for d in trip["itinerary"] if d["hotel"])
    tickets = sum(i["cost"] for d in trip["itinerary"] for i in d["items"])
    assert nights > 0 and trip["travelers"] == 1
    assert (trip["total_cost"], trip["group_cost"], trip["rooms"]) == (tickets + nights, tickets + nights, 1)

    two = client.patch(f"{API}/trips/{trip['id']}", json={"travelers": 2}, headers=me).json()
    assert two["rooms"] == 1 and two["group_cost"] == 2 * tickets + nights
    assert two["total_cost"] == -(-(2 * tickets + nights) // 2) < trip["total_cost"]

    three = client.patch(f"{API}/trips/{trip['id']}", json={"travelers": 3}, headers=me).json()
    assert three["rooms"] == 2 and three["group_cost"] == 3 * tickets + 2 * nights

    cards = client.get(f"{API}/trips", headers=me).json()
    card = next(c for c in (cards["data"] if isinstance(cards, dict) else cards) if c["id"] == trip["id"])
    assert (card["total_cost"], card["group_cost"]) == (three["total_cost"], three["group_cost"])


def test_budget_is_compared_per_person(client, me, world):  # noqa: F811
    trip = generate(client, me, world)
    budget = trip["total_cost"] - 1  # just under the cost for one
    over = client.patch(f"{API}/trips/{trip['id']}", json={"budget_total": budget}, headers=me).json()
    assert over["over_budget"] is True
    shared = client.patch(f"{API}/trips/{trip['id']}", json={"travelers": 2}, headers=me).json()
    assert shared["over_budget"] is (shared["total_cost"] > budget)  # sharing a room brings it under


def test_summary_uses_the_same_per_person_figures(client, me, world):  # noqa: F811
    trip = generate(client, me, world)
    three = client.patch(f"{API}/trips/{trip['id']}", json={"travelers": 3}, headers=me).json()
    s = client.get(f"{API}/trips/{trip['id']}/summary", headers=me).json()
    assert (s["travelers"], s["rooms"], s["group_cost"]) == (3, 2, three["group_cost"])
    assert s["costs"]["total"] == three["total_cost"]  # same figure as the trip page
    assert s["costs"]["hotels"] + s["costs"]["tickets"] + s["costs"]["other"] == s["costs"]["total"]
    first = s["hotels"][0]
    assert first["rooms"] == 2 and first["subtotal"] == first["price_per_night"] * first["nights"] * 2
