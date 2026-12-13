"""PRIV-002: a traveler downloads everything kept about them, and deletes the account (owner decision: immediate,
refused while a paid stay is ahead; bookings and payments kept anonymised, DB-004)."""

import json

from sqlalchemy import select

from app.core import clock, mailer, storage
from app.core.audit import AuditEvent
from app.core.database import SessionLocal
from app.core.jobs import Job
from app.modules.accounts.models import User
from app.modules.ai_quality.models import NLQuery
from app.modules.bookings.models import Booking
from app.modules.bookings.service import DELETED_TRAVELER
from app.modules.chat.models import ChatMessage
from app.modules.companies.models import Review
from app.modules.places.models import Scan
from app.modules.trips.models import Trip
from tests.conftest import API, auth_header
from tests.test_bookings import book, confirmed, pay, stay  # noqa: F401  (fixture and helpers)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_scans import photo
from tests.test_trips import admin, uid  # noqa: F401  (fixture and helper)


def me(client, headers) -> dict:
    return client.get(f"{API}/me", headers=headers).json()


def test_export_has_my_data_and_no_secrets(client, stay):  # noqa: F811
    traveler = stay["me"]
    booking = book(client, stay).json()
    client.post(f"{API}/scans", files={"photo": photo("", 0.2)}, headers=traveler)
    res = client.get(f"{API}/me/export", headers=traveler)
    assert res.status_code == 200 and "attachment" in res.headers["content-disposition"]
    data = res.json()
    assert data["profile"]["email"] == me(client, traveler)["email"] and "password_hash" not in data["profile"]
    assert [b["id"] for b in data["bookings"]] == [booking["id"]] and data["bookings"][0]["guest_name"] == "Sara Ali"
    assert len(data["scans"]) == 1 and "signature=" in data["scans"][0]["image_url"]
    assert data["signed_in_devices"] and "refresh_jti_hash" not in json.dumps(data)
    other = auth_header(client, f"other-{uid()}@test.dev")
    assert client.get(f"{API}/me/export", headers=other).json()["bookings"] == []


def test_deleting_the_account(client, stay):  # noqa: F811
    traveler = stay["me"]
    user = me(client, traveler)
    with SessionLocal() as db:
        trip = Trip(user_id=user["id"], title="Honeymoon", days=3, budget_level="mid", share_token=f"t{uid()}")
        db.add(trip)
        db.flush()
        db.add(ChatMessage(trip_id=trip.id, role="user", content="My wife is pregnant, no long walks"))
        db.commit()
        trip_id = trip.id
    scan = client.post(f"{API}/scans", files={"photo": photo("", 0.2)}, headers=traveler).json()
    pending = book(client, stay).json()
    with SessionLocal() as db:
        db.add(Review(company_id=stay["company_id"], user_id=user["id"], rating=1, comment="Rude staff"))
        db.add(NLQuery(user_id=user["id"], question="hotels near my flat in Zamalek"))
        db.add(Job(kind="email.send", payload={"to": user["email"], "subject": "s", "body": "b"}, run_at=clock.now()))
        db.commit()
        photo_path = storage._path_of(db.get(Scan, scan["scan_id"]).image_url)
    assert photo_path.is_file()

    assert (
        client.request("DELETE", f"{API}/me", json={"password": "wrong-password"}, headers=traveler).status_code == 400
    )
    mailer.outbox.clear()
    res = client.request("DELETE", f"{API}/me", json={"password": "password123"}, headers=traveler)
    assert res.status_code == 204, res.text

    assert client.get(f"{API}/me", headers=traveler).status_code == 401  # signed out everywhere
    login = client.post(f"{API}/auth/login", json={"email": user["email"], "password": "password123"})
    assert login.status_code == 401
    assert not photo_path.exists()
    with SessionLocal() as db:
        assert db.get(User, user["id"]) is None
        assert db.get(Trip, trip_id) is None
        assert db.scalar(select(ChatMessage).where(ChatMessage.trip_id == trip_id)) is None
        assert db.get(Scan, scan["scan_id"]) is None
        assert db.scalar(select(Review).where(Review.user_id == user["id"])) is None
        assert db.scalar(select(NLQuery).where(NLQuery.question.contains("Zamalek"))) is None
        assert db.scalar(select(Job).where(Job.payload["to"].astext == user["email"])) is None
        kept = db.get(Booking, pending["id"])
        assert (kept.status, kept.user_id, kept.guest_name) == ("cancelled", None, DELETED_TRAVELER)
        row = db.scalar(
            select(AuditEvent).where(AuditEvent.action == "account.delete", AuditEvent.target_id == user["id"])
        )
        assert row is not None and row.actor_user_id is None
    assert any(m.subject.startswith("Booking cancelled by the traveler") for m in mailer.outbox)
    assert auth_header(client, user["email"])  # the address can sign up again


def test_not_while_a_paid_stay_is_ahead(client, stay):  # noqa: F811
    booking = confirmed(client, stay)
    pay(client, stay, booking["id"])
    res = client.request("DELETE", f"{API}/me", json={"password": "password123"}, headers=stay["me"])
    assert res.status_code == 409 and f"#{booking['id']}" in res.json()["detail"]


def test_company_and_admin_accounts_are_closed_by_egyptora(client, stay, admin):  # noqa: F811
    for headers in (stay["seller"], admin):
        res = client.request("DELETE", f"{API}/me", json={"password": "password123"}, headers=headers)
        assert res.status_code == 403 and "egyptora1@gmail.com" in res.json()["detail"]
