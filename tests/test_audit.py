"""SEC-014: admin and company actions leave an append-only audit row: actor, target, before/after."""

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.audit import AuditEvent
from app.core.database import SessionLocal
from tests.conftest import API
from tests.test_bookings import book, confirmed, pay, stay  # noqa: F401  (fixture and helpers)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin, uid  # noqa: F401  (fixture and helper)


def rows(target_type: str, target_id: int) -> list[AuditEvent]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(AuditEvent)
                .where(AuditEvent.target_type == target_type, AuditEvent.target_id == target_id)
                .order_by(AuditEvent.id)
            )
        )


def admin_id(client, admin) -> int:  # noqa: F811
    return client.get(f"{API}/me", headers=admin).json()["id"]


def test_company_approval_and_suspension(client, admin, company):  # noqa: F811
    _, company_id = company(f"Audit Co {uid()}")
    approve = rows("company", company_id)[-1]
    assert approve.action == "company.approve" and approve.actor_role == "admin"
    assert approve.actor_user_id == admin_id(client, admin)
    assert approve.before == {"status": "pending"} and approve.after["status"] == "approved"
    res = client.post(f"{API}/admin/companies/{company_id}/suspend", headers=admin)
    assert res.status_code == 200
    suspend = rows("company", company_id)[-1]
    assert (suspend.action, suspend.before, suspend.after) == (
        "company.suspend", {"status": "approved"}, {"status": "suspended", "paused_offers": 0},
    )  # fmt: skip
    assert suspend.request_id == res.headers["x-request-id"]


def test_offer_flags_and_price_changes(client, admin, stay):  # noqa: F811
    offer_id = stay["offer"]["id"]
    res = client.patch(f"{API}/company/offers/{offer_id}", json={"price_per_night": 900}, headers=stay["seller"])
    assert res.status_code == 200, res.text
    change = rows("offer", offer_id)[-1]
    assert (change.action, change.actor_role) == ("offer.update", "company")
    assert (change.before, change.after) == ({"price_per_night": 1000}, {"price_per_night": 900})
    client.post(f"{API}/admin/offers/{offer_id}/flag", json={"reason": "Too cheap to be real"}, headers=admin)
    client.post(f"{API}/admin/offers/{offer_id}/unflag", headers=admin)
    flag, unflag = rows("offer", offer_id)[-2:]
    assert flag.action == "offer.flag" and flag.after == {"status": "flagged", "reason": "Too cheap to be real"}
    assert unflag.action == "offer.unflag" and unflag.before["status"] == "flagged"


def test_booking_decisions_and_a_staff_cancellation(client, admin, stay):  # noqa: F811
    booking = confirmed(client, stay)
    pay(client, stay, booking["id"])
    res = client.post(f"{API}/admin/bookings/{booking['id']}/cancel", json={"reason": "Hotel closed"}, headers=admin)
    assert res.status_code == 200, res.text
    confirm, cancel = [r for r in rows("booking", booking["id"]) if r.action.startswith("booking.")]
    assert (confirm.action, confirm.actor_role, confirm.after) == (
        "booking.confirm",
        "company",
        {"status": "confirmed"},
    )
    assert cancel.actor_role == "admin" and cancel.before["status"] == "paid"
    assert cancel.after == {"status": "cancelled", "reason": "Hotel closed", "refunded": True}
    other = book(client, stay).json()
    client.post(f"{API}/company/bookings/{other['id']}/reject", json={"reason": "Full"}, headers=stay["seller"])
    assert rows("booking", other["id"])[-1].after == {"status": "rejected", "reason": "Full"}


def test_every_other_admin_write_is_recorded_too(client, admin):  # noqa: F811
    city = client.post(f"{API}/admin/cities", json={"name": f"Audit City {uid()}"}, headers=admin).json()
    client.patch(f"{API}/admin/cities/{city['id']}", json={"description": "By the sea"}, headers=admin)
    (update,) = rows("city", city["id"])
    assert update.action == "PATCH /api/v1/admin/cities/{city_id}" and update.actor_role == "admin"
    assert update.before is None and update.after is None
    with SessionLocal() as db:
        assert db.scalar(select(AuditEvent).where(AuditEvent.action == "POST /api/v1/admin/cities").limit(1))


def test_failed_and_traveler_requests_are_not_recorded(client, admin, stay):  # noqa: F811
    with SessionLocal() as db:
        before = db.query(AuditEvent).count()
    assert client.post(f"{API}/admin/companies/999999/suspend", headers=admin).status_code == 404
    assert book(client, stay).status_code == 201  # a traveler's booking isn't staff activity
    with SessionLocal() as db:
        assert db.query(AuditEvent).count() == before


def test_rows_cannot_be_changed_or_deleted(client, admin, company):  # noqa: F811
    _, company_id = company(f"Audit Lock {uid()}")
    row_id = rows("company", company_id)[-1].id
    for sql in ("UPDATE audit_events SET action = 'x' WHERE id = :id", "DELETE FROM audit_events WHERE id = :id"):
        with SessionLocal() as db, pytest.raises(DBAPIError, match="append-only"):
            db.execute(text(sql), {"id": row_id})
    with SessionLocal() as db:  # deleting the acting user only clears the actor id
        db.execute(text("UPDATE audit_events SET actor_user_id = NULL WHERE id = :id"), {"id": row_id})
        db.rollback()


def test_the_admin_reads_and_filters_the_log(client, admin, company, stay):  # noqa: F811
    _, company_id = company(f"Audit Read {uid()}")
    page = client.get(f"{API}/admin/audit", params={"target_type": "company", "target_id": company_id}, headers=admin)
    assert page.status_code == 200
    (entry,) = page.json()["data"]
    assert entry["action"] == "company.approve" and entry["actor_email"] == "trips-admin@test.dev"
    only_bookings = client.get(f"{API}/admin/audit", params={"action": "booking."}, headers=admin).json()["data"]
    assert all(e["action"].startswith("booking.") for e in only_bookings)
    assert client.get(f"{API}/admin/audit", headers=stay["seller"]).status_code == 403
