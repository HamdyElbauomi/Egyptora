"""AI-008: with production AI settings (AI_MOCK=false, no model) the AI features still work from the user's input.

Trip planning and review sentiment use their rule-based versions; monument recognition answers "not sure"
instead of a made-up monument. Fallbacks are logged with counts only, never the user's text.
"""

import logging

import pytest

from app.ai import fallback
from app.core.config import Settings, check_settings, settings
from tests.conftest import API
from tests.test_reviews_stats import finished_stay
from tests.test_scans import admin as scans_admin  # noqa: F401  (pytest fixtures)
from tests.test_scans import monument, photo, traveler  # noqa: F401
from tests.test_trips import admin, generate, make_company, me, uid, world  # noqa: F401


@pytest.fixture
def production_ai(monkeypatch):
    """The AI settings a production server must have: no fixed sample answers, no model configured."""
    monkeypatch.setattr(settings, "ai_mock", False)
    monkeypatch.setattr(settings, "use_llm", False)
    assert not settings.llm_ready


def test_production_still_refuses_ai_mock():
    prod = dict(
        environment="prod", jwt_secret="x" * 48, rate_limits_enabled=True, expose_ai_routes=False,
        smtp_host="smtp.example.com", payment_provider="fake", demo_mode=True,
        database_url="postgresql+psycopg://app:placeholder@db.internal/egyptora",
        readonly_database_url="postgresql+psycopg://ai_reader:placeholder@db.internal/egyptora",
        cors_origins=["https://e.example"], frontend_url="https://e.example", public_api_url="https://api.e.example",
    )  # fmt: skip
    check_settings(Settings(_env_file=None, ai_mock=False, **prod))
    with pytest.raises(Exception, match="AI_MOCK"):
        check_settings(Settings(_env_file=None, ai_mock=True, **prod))


# ---------- trip planning ----------


def first_stop(trip: dict, city_id: int) -> int:
    day = next(d for d in trip["itinerary"] if d["city_id"] == city_id)
    return next(i["place_id"] for i in day["items"] if i["place_id"])


def test_trip_planning_works_and_follows_the_travelers_choices(client, me, world, production_ai):  # noqa: F811
    history = generate(client, me, world)  # interests: history; cities A then B; 3 days
    assert history["days"] == 3 and len(history["itinerary"]) == 3
    assert [d["city_id"] for d in history["itinerary"]][0] == world["A"]
    assert {d["city_id"] for d in history["itinerary"]} == {world["A"], world["B"]}
    # places matching the chosen interests come first
    assert first_stop(history, world["A"]) in {world["a1"], world["a2"], world["a4"]}
    assert first_stop(history, world["B"]) == world["b1"]

    food = generate(client, me, world, interest_ids=[world["food"]])
    assert first_stop(food, world["A"]) == world["a3"] and first_stop(food, world["B"]) == world["b2"]

    only_b = generate(client, me, world, city_ids=[world["B"]], days=1)
    assert {d["city_id"] for d in only_b["itinerary"]} == {world["B"]}
    assert all(item["place_id"] in {world["b1"], world["b2"], None} for item in only_b["itinerary"][0]["items"])


# ---------- review sentiment ----------


def test_review_sentiment_reads_the_text(client, admin, production_ai):  # noqa: F811
    seller = make_company(client, admin, f"Sentiment Co {uid()}")
    company_id = client.get(f"{API}/company/me", headers=seller).json()["id"]
    reviews = ["Great guide, very friendly", "The bus was late and the room was dirty", "We visited on Monday"]
    res = client.post(f"{API}/admin/companies/{company_id}/analyze-reviews", json={"reviews": reviews}, headers=admin)
    assert res.status_code == 200, res.text
    out = res.json()
    assert [i["sentiment"] for i in out["items"]] == ["positive", "negative", "neutral"]
    assert "late pickup or delays" in out["top_complaints"] and "cleanliness" in out["top_complaints"]
    assert out["positive_share"] == round(1 / 3, 3)


def test_a_traveler_can_review_with_a_comment(client, me, world, db, production_ai):  # noqa: F811
    finished_stay(client, db, me, world["co1"], world["offer_a_cheap"])
    company_id = client.get(f"{API}/company/me", headers=world["co1"]).json()["id"]
    body = {"rating": 2, "comment": "Pickup was late and the guide was rude"}
    res = client.post(f"{API}/companies/{company_id}/reviews", json=body, headers=me)
    assert res.status_code == 201, res.text
    assert res.json()["review"]["sentiment"] == "negative"


# ---------- monument recognition ----------


def test_scan_without_a_model_says_not_sure_instead_of_guessing(client, traveler, monument, production_ai):  # noqa: F811
    # this photo would be recognised under AI_MOCK; without a model nothing may be made up
    res = client.post(f"{API}/scans", files={"photo": photo(monument["recognition_label"], 0.99)}, headers=traveler)
    assert res.status_code == 201, res.text
    out = res.json()
    assert out["status"] != "recognized" and out["place"] is None and out["confidence"] == 0.0


# ---------- logging ----------


def test_fallbacks_are_logged_without_the_users_text(client, admin, production_ai, caplog, monkeypatch):  # noqa: F811
    monkeypatch.setattr(fallback, "_announced", set())
    secret_words = "Private remark from Mona about room 214"
    with caplog.at_level(logging.INFO, logger="egyptora.ai.fallback"):
        seller = make_company(client, admin, f"Log Co {uid()}")
        company_id = client.get(f"{API}/company/me", headers=seller).json()["id"]
        for _ in range(2):
            client.post(
                f"{API}/admin/companies/{company_id}/analyze-reviews", json={"reviews": [secret_words]}, headers=admin
            )
    records = [r for r in caplog.records if r.name == "egyptora.ai.fallback"]
    assert [r.levelname for r in records] == ["WARNING", "INFO"]  # announced once, then counted quietly
    message = records[0].getMessage()
    assert "review sentiment" in message and "reviews=1" in message
    assert all("Mona" not in r.getMessage() and "214" not in r.getMessage() for r in records)
