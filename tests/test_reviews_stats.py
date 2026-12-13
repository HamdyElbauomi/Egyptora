"""Feature: company reviews (traveler, public, company insights) and the admin overview.

Reviews come only from paid stays that have ended, one per booking (BL-001).
"""

from datetime import date, timedelta

from sqlalchemy import text

from app.core import clock
from tests.conftest import API, auth_header
from tests.test_trips import admin, generate, make_company, me, uid, world  # pytest fixtures

SOON = clock.today() + timedelta(days=20)


def company_id(client, headers):
    return client.get(f"{API}/company/me", headers=headers).json()["id"]


def review(client, headers, cid, **body):
    return client.post(f"{API}/companies/{cid}/reviews", json=body, headers=headers)


def finished_stay(client, db, traveler, seller, offer_id, ended_days_ago=1, until="paid"):
    """Book, confirm, pay with the test card, then move the stay into the past (bookings can't be made for past
    dates, so the test moves it in the database)."""
    body = {
        "offer_id": offer_id,
        "check_in": SOON.isoformat(),
        "nights": 2,
        "guest_name": "Rana",
        "guest_phone": "01001234567",
        "accept_terms": True,
    }
    b = client.post(f"{API}/bookings", json=body, headers=traveler)
    assert b.status_code == 201, b.text
    b = b.json()
    if until in ("confirmed", "paid"):
        assert client.post(f"{API}/company/bookings/{b['id']}/confirm", headers=seller).status_code == 200
    if until == "paid":
        payment = client.post(f"{API}/bookings/{b['id']}/pay", headers=traveler).json()
        done = client.post(f"{API}/payments/{payment['id']}/fake-complete", json={"success": True}, headers=traveler)
        assert done.status_code == 200, done.text
    check_in = clock.today() - timedelta(days=2 + ended_days_ago)
    db.execute(text("UPDATE bookings SET check_in = :d WHERE id = :id"), {"d": check_in, "id": b["id"]})
    db.commit()
    return b


def test_only_finished_paid_stays_can_be_reviewed(client, me, world, db):
    co1, co2 = company_id(client, world["co1"]), company_id(client, world["co2"])

    # the old loophole: choosing a company's offer in a free trip is no longer enough
    generate(client, me, world)  # low budget: every night is with company one
    assert review(client, me, co1, rating=1).status_code == 403

    # a stay that isn't paid, or hasn't ended, can't be reviewed either
    pending = finished_stay(client, db, me, world["co1"], world["offer_a_cheap"], until="pending")
    assert review(client, me, co1, rating=1, booking_id=pending["id"]).status_code == 403
    confirmed = finished_stay(client, db, me, world["co1"], world["offer_a_cheap"], until="confirmed")
    assert review(client, me, co1, rating=1, booking_id=confirmed["id"]).status_code == 403
    future = finished_stay(
        client, db, me, world["co1"], world["offer_a_cheap"], ended_days_ago=-1
    )  # checks out tomorrow
    res = review(client, me, co1, rating=1, booking_id=future["id"])
    assert res.status_code == 403 and "check-out day" in res.json()["detail"]
    assert review(client, me, co1, rating=1).status_code == 403  # nothing finished yet

    stay = finished_stay(client, db, me, world["co1"], world["offer_a_cheap"])
    added = review(client, me, co1, rating=5, comment="Great guide, very friendly")
    assert added.status_code == 201, added.text
    added = added.json()
    assert added["review"]["sentiment"] == "positive" and added["review"]["reviewer_name"] == "Test"
    # initial score 3.7 from the checklist (google 4.0, 5 years, social 4); (10*3.7 + 5) / 11 = 3.8
    assert added["reviews_count"] == 1 and added["trust_score"] == 3.8

    assert review(client, me, co1, rating=4, booking_id=stay["id"]).status_code == 409  # same stay again
    assert review(client, me, co1, rating=4).status_code == 409  # every finished stay already reviewed
    assert review(client, me, co2, rating=1, comment="bad").status_code == 403  # never stayed with them
    assert review(client, me, co2, rating=1, booking_id=stay["id"]).status_code == 403  # stay with someone else
    other = auth_header(client, f"rv-{uid()}@test.dev")
    assert review(client, other, co1, rating=1, booking_id=stay["id"]).status_code == 403  # not their booking
    assert review(client, world["co1"], co1, rating=5).status_code == 403  # companies can't review

    # a second finished stay earns a second review; checking out today is enough
    finished_stay(client, db, me, world["co1"], world["offer_a_cheap"], ended_days_ago=0)
    assert review(client, me, co1, rating=4).status_code == 201

    public = client.get(f"{API}/companies/{co1}/reviews").json()
    assert public["total"] == 2 and public["data"][-1]["comment"] == "Great guide, very friendly"


def test_company_insights(client, me, world, db):
    co1 = company_id(client, world["co1"])
    second = auth_header(client, f"rv2-{uid()}@test.dev")
    third = auth_header(client, f"rv3-{uid()}@test.dev")
    for traveler in (me, second, third):
        finished_stay(client, db, traveler, world["co1"], world["offer_a_cheap"])
    review(client, me, co1, rating=5, comment="Amazing trip, the hotel was clean")
    review(client, second, co1, rating=2, comment="Bus was late and the room was dirty")
    review(client, third, co1, rating=4)  # no comment -> no sentiment

    mine = client.get(f"{API}/company/reviews", headers=world["co1"]).json()
    assert mine["total"] == 3 and mine["data"][0]["sentiment"] is None

    insights = client.get(f"{API}/company/reviews/insights", headers=world["co1"]).json()
    assert insights["reviews_count"] == 3 and insights["average_rating"] == round(11 / 3, 2)
    assert insights["rating_counts"] == {"1": 0, "2": 1, "3": 0, "4": 1, "5": 1}
    assert insights["sentiment_counts"] == {"positive": 1, "neutral": 0, "negative": 1}
    assert insights["positive_share"] == 0.5
    assert insights["top_complaints"][:2] == ["late pickup or delays", "cleanliness"]
    assert [r["rating"] for r in insights["recent_negative"]] == [2]
    assert client.get(f"{API}/company/reviews/insights", headers=me).status_code == 403


def test_unapproved_company_has_no_public_reviews(client, admin):
    form = {
        "owner_name": "Owner",
        "email": f"pending-{uid()}@reviews.dev",
        "password": "password123",
        "company_name": f"Pending Reviews {uid()}",
        "license_no": "ETA-9",
        "accept_terms": "true",
    }
    res = client.post(
        f"{API}/company/register", data=form, files={"license_file": ("l.pdf", b"%PDF", "application/pdf")}
    )
    cid = res.json()["company"]["id"]
    assert client.get(f"{API}/companies/{cid}/reviews").status_code == 404
    traveler = auth_header(client, f"rv4-{uid()}@test.dev")
    assert review(client, traveler, cid, rating=5).status_code == 404


def test_admin_overview(client, admin, me, world):
    trip = generate(client, me, world)
    client.post(f"{API}/trips/{trip['id']}/share", headers=me)
    make_company(client, admin, f"Approved {uid()}")
    form = {
        "owner_name": "Owner",
        "email": f"waiting-{uid()}@stats.dev",
        "password": "password123",
        "company_name": f"Waiting {uid()}",
        "license_no": "ETA-2",
        "accept_terms": "true",
    }
    client.post(f"{API}/company/register", data=form, files={"license_file": ("l.pdf", b"%PDF", "application/pdf")})

    s = client.get(f"{API}/admin/stats", headers=admin)
    assert s.status_code == 200, s.text
    s = s.json()
    keys = {
        "users",
        "trips",
        "companies",
        "offers",
        "catalog",
        "reviews",
        "ai",
        "bookings",
        "top_destinations",
        "needs_attention",
    }
    assert set(s) == keys
    days = s["trips"]["per_day"]
    assert len(days) == 14 and days == sorted(days, key=lambda d: d["date"]) and days[-1]["trips"] >= 1
    names = [c["city_name"] for c in s["top_destinations"]]
    assert f"Alpha {world['tag']}" in names or len(names) == 5  # the busiest cities may be other tests'
    assert all(0 < c["share"] <= 1 for c in s["top_destinations"])
    assert s["users"]["travelers"] >= 1 and s["users"]["admins"] >= 1
    assert s["trips"]["total"] >= 1 and s["trips"]["shared"] >= 1 and s["trips"]["avg_days"] is not None
    assert s["companies"]["pending"] >= 1 and s["needs_attention"]["pending_companies"] == s["companies"]["pending"]
    assert s["offers"]["active"] >= 4 and s["offers"]["nights_booked_in_trips"] >= 3
    assert s["catalog"]["hotels"] >= 3
    assert client.get(f"{API}/admin/stats", headers=me).status_code == 403
