"""PRIV-004: the daily clean-up deletes each kind of data after its period (owner decision 2026-12-13)."""

from datetime import timedelta

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from app.core import clock, storage
from app.core.audit import AuditEvent
from app.core.database import SessionLocal
from app.core.retention import apply_retention
from app.modules.accounts.models import User, UserSession
from app.modules.bookings.models import Booking
from app.modules.chat.models import ChatMessage
from app.modules.payments.models import Payment
from app.modules.places.models import Scan
from app.modules.trips.models import Trip
from tests.conftest import API, auth_header, image_bytes
from tests.test_bookings import confirmed, pay, stay  # noqa: F401  (fixture and helpers)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin, uid  # noqa: F401  (fixture and helper)

DAY = timedelta(days=1)


def user_id(client, headers) -> int:
    return client.get(f"{API}/me", headers=headers).json()["id"]


def scan_of(client, headers, allow_training: bool) -> int:
    data = {"allow_training": "true" if allow_training else "false"}
    files = {"photo": ("p.jpg", image_bytes(), "image/jpeg")}
    return client.post(f"{API}/scans", files=files, data=data, headers=headers).json()["scan_id"]


def test_each_kind_of_data_goes_after_its_period(client, stay):  # noqa: F811
    traveler = stay["me"]
    me = user_id(client, traveler)
    now = clock.now()
    old_scan, kept_for_training, new_scan = (scan_of(client, traveler, t) for t in (False, True, False))
    booking = confirmed(client, stay)
    pay(client, stay, booking["id"])
    with SessionLocal() as db:
        trip = Trip(user_id=me, title="Old trip", days=2, budget_level="mid")
        db.add(trip)
        db.flush()
        db.add_all([
            ChatMessage(trip_id=trip.id, role="user", content="old message", created_at=now - 400 * DAY),
            ChatMessage(trip_id=trip.id, role="user", content="new message"),
            AuditEvent(action="old.action", created_at=now - 3 * 365 * DAY),
            AuditEvent(action="recent.action", created_at=now - 365 * DAY),
        ])  # fmt: skip
        db.execute(update(Scan).where(Scan.id.in_([old_scan, kept_for_training])).values(created_at=now - 400 * DAY))
        db.execute(update(Booking).where(Booking.id == booking["id"]).values(check_in=clock.today() - 6 * 365 * DAY))
        db.execute(update(UserSession).where(UserSession.user_id == me).values(expires_at=now - 40 * DAY))
        db.commit()
        old_file = storage._path_of(db.get(Scan, old_scan).image_url)

    with SessionLocal() as db:
        gone = apply_retention(db)
    assert gone["chat_messages"] >= 1 and gone["scans"] >= 1 and gone["bookings"] >= 1 and gone["audit_events"] >= 1

    with SessionLocal() as db:
        assert [m.content for m in db.scalars(select(ChatMessage).where(ChatMessage.trip_id == trip.id))] == [
            "new message"
        ]
        assert db.get(Scan, old_scan) is None and not old_file.exists()
        assert db.get(Scan, kept_for_training) is not None and db.get(Scan, new_scan) is not None
        assert db.get(Booking, booking["id"]) is None
        assert db.scalar(select(Payment).where(Payment.booking_id == booking["id"])) is None
        actions = set(db.scalars(select(AuditEvent.action)))
        assert "old.action" not in actions and "recent.action" in actions
        assert db.scalar(select(UserSession).where(UserSession.user_id == me)) is None


def test_unconfirmed_accounts_go_after_30_days(client):
    old, recent, confirmed_user = (f"{n}-{uid()}@test.dev" for n in ("unconfirmed-old", "unconfirmed-new", "ok"))
    for email in (old, recent):
        body = {"name": "Unconfirmed", "email": email, "password": "password123", "accept_terms": True}
        assert client.post(f"{API}/auth/register", json=body).status_code == 201
    auth_header(client, confirmed_user)  # confirms the email
    with SessionLocal() as db:
        db.execute(update(User).where(User.email.in_([old, confirmed_user])).values(created_at=clock.now() - 31 * DAY))
        db.commit()
    with SessionLocal() as db:
        apply_retention(db)
    with SessionLocal() as db:
        left = set(db.scalars(select(User.email).where(User.email.in_([old, recent, confirmed_user]))))
    assert left == {recent, confirmed_user}


def test_the_audit_trail_stays_append_only_inside_its_period():
    with SessionLocal() as db:
        db.add(AuditEvent(action="young.action", created_at=clock.now() - 300 * DAY))
        db.commit()
        with pytest.raises(DBAPIError, match="append-only"):
            db.execute(text("DELETE FROM audit_events WHERE action = 'young.action'"))
        db.rollback()
