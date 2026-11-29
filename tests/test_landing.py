"""Landing page content: ready-made trips (admin-curated) and the offer of the week."""

from tests.conftest import API, auth_header
from tests.test_offers import PDF, company, hotel, offer  # noqa: F401  pytest fixtures and helper
from tests.test_trips import admin, uid  # noqa: F401  pytest fixtures


def make_city(client, admin, name):
    return client.post(f"{API}/admin/cities", json={"name": name}, headers=admin).json()["id"]


def test_admin_curates_ready_made_trips(client, admin):
    tag = uid()
    a, b = make_city(client, admin, f"Tmpl A {tag}"), make_city(client, admin, f"Tmpl B {tag}")
    history = client.post(f"{API}/admin/interests", json={"name": f"Tmpl H {tag}"}, headers=admin).json()["id"]
    body = {
        "title": f"Classic {tag}",
        "summary": "Temples and the Nile.",
        "days": 9,
        "city_ids": [b, a, b],
        "interest_ids": [history],
        "position": -100,
    }
    res = client.post(f"{API}/admin/trip-templates", json=body, headers=admin)
    assert res.status_code == 201, res.text
    tmpl = res.json()
    assert [c["id"] for c in tmpl["cities"]] == [b, a]  # visiting order kept, repeats dropped
    assert tmpl["interests"] == [{"id": history, "name": f"Tmpl H {tag}"}] and tmpl["budget_level"] == "mid"

    landing = client.get(f"{API}/landing").json()
    assert landing["ready_trips"][0]["id"] == tmpl["id"]  # lowest position first

    hidden = client.patch(
        f"{API}/admin/trip-templates/{tmpl['id']}", json={"is_active": False, "city_ids": [a]}, headers=admin
    )
    assert hidden.status_code == 200 and [c["id"] for c in hidden.json()["cities"]] == [a]
    assert tmpl["id"] not in [t["id"] for t in client.get(f"{API}/landing").json()["ready_trips"]]
    assert tmpl["id"] in [t["id"] for t in client.get(f"{API}/admin/trip-templates", headers=admin).json()]

    bad = client.post(f"{API}/admin/trip-templates", json={**body, "city_ids": [999999]}, headers=admin)
    assert bad.status_code == 400
    assert client.post(f"{API}/admin/trip-templates", json={**body, "city_ids": []}, headers=admin).status_code == 422
    traveler = auth_header(client, f"tmpl-trav-{tag}@test.dev")
    assert client.get(f"{API}/admin/trip-templates", headers=traveler).status_code == 403

    assert client.delete(f"{API}/admin/trip-templates/{tmpl['id']}", headers=admin).status_code == 204
    assert client.patch(f"{API}/admin/trip-templates/{tmpl['id']}", json={}, headers=admin).status_code == 404


def test_offer_of_the_week_is_the_biggest_saving(client, hotel, company):
    h = hotel(f"Week Hotel {uid()}", stars=5)
    pricey, _ = company(f"Pricey {uid()}", social=5)
    cheap, _ = company(f"Cheap {uid()}", social=5)
    offer(client, pricey, h["id"], 950_000)
    best = offer(client, cheap, h["id"], 50_000, board="half_board", free_cancellation=True)

    featured = client.get(f"{API}/landing").json()["featured_offer"]
    assert featured["offer_id"] == best["id"] and featured["hotel_id"] == h["id"]
    assert featured["offers_count"] == 2 and featured["highest_price"] == 950_000
    assert featured["saving_per_night"] == 900_000 and featured["is_best_value"] is True
    assert featured["board"] == "half_board" and featured["company"]["name"].startswith("Cheap")


def test_landing_stats_count_what_exists(client):
    stats = client.get(f"{API}/landing").json()["stats"]
    assert set(stats) == {"verified_companies", "hotels_with_offers", "places", "cities"}
    assert all(isinstance(v, int) and v >= 0 for v in stats.values())


def test_company_public_offers(client, hotel, company):
    h = hotel(f"Public Offers Hotel {uid()}")
    seller, company_id = company(f"Public Seller {uid()}")
    offer(client, seller, h["id"], 1200, board="half_board", room_type="Suite")
    offer(client, seller, h["id"], 900)
    res = client.get(f"{API}/companies/{company_id}/offers")
    assert res.status_code == 200
    rows = res.json()
    assert [r["price_per_night"] for r in rows] == [900, 1200] and rows[1]["board"] == "half_board"
    assert rows[0]["hotel_name"] == h["name"] and rows[0]["city_name"]
    assert client.get(f"{API}/companies/999999/offers").status_code == 404
