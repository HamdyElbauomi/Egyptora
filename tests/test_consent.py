"""PRIV-001: signing up and booking need the policies accepted; the version and time are stored per user, and a
new version of the terms is asked for again."""

from sqlalchemy import select

from app.core import legal
from app.core.database import SessionLocal
from app.core.legal import Consent
from tests.conftest import API
from tests.test_bookings import book, stay  # noqa: F401  (fixture and helper)
from tests.test_offers import PDF, company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin, uid  # noqa: F401  (fixture and helper)


def consents(user_id: int) -> list[tuple[str, str, int | None]]:
    with SessionLocal() as db:
        rows = db.scalars(select(Consent).where(Consent.user_id == user_id).order_by(Consent.id))
        return [(c.kind, c.version, c.booking_id) for c in rows]


def test_sign_up_needs_the_terms_and_stores_the_version(client):
    body = {"name": "Laila", "email": f"laila-{uid()}@test.dev", "password": "password123"}
    assert client.post(f"{API}/auth/register", json=body).status_code == 422
    assert client.post(f"{API}/auth/register", json=body | {"accept_terms": False}).status_code == 422
    res = client.post(f"{API}/auth/register", json=body | {"accept_terms": True})
    assert res.status_code == 201
    me = client.get(f"{API}/me", headers={"Authorization": f"Bearer {res.json()['access_token']}"}).json()
    assert me["needs_terms"] is False and consents(me["id"]) == [("terms", legal.TERMS_VERSION, None)]


def test_a_new_version_of_the_terms_is_asked_for_again(client, monkeypatch):
    body = {"name": "Karim", "email": f"karim-{uid()}@test.dev", "password": "password123", "accept_terms": True}
    headers = {"Authorization": f"Bearer {client.post(f'{API}/auth/register', json=body).json()['access_token']}"}
    monkeypatch.setattr(legal, "TERMS_VERSION", "2027-01-01")
    assert client.get(f"{API}/me", headers=headers).json()["needs_terms"] is True
    assert client.post(f"{API}/me/consents", json={"kind": "terms"}, headers=headers).status_code == 201
    me = client.get(f"{API}/me", headers=headers).json()
    assert me["needs_terms"] is False and [v for _, v, _ in consents(me["id"])][-1] == "2027-01-01"


def test_company_sign_up_needs_the_terms(client):
    form = {"owner_name": "Owner", "email": f"co-{uid()}@test.dev", "password": "password123",
            "company_name": f"Consent Co {uid()}", "license_no": "ETA-1"}  # fmt: skip
    files = {"license_file": ("l.pdf", PDF, "application/pdf")}
    assert client.post(f"{API}/company/register", data=form, files=files).status_code == 422
    assert client.post(f"{API}/company/register", data=form | {"accept_terms": "false"}, files=files).status_code == 422
    res = client.post(f"{API}/company/register", data=form | {"accept_terms": "true"}, files=files)
    assert res.status_code == 201, res.text
    me = client.get(f"{API}/me", headers={"Authorization": f"Bearer {res.json()['access_token']}"}).json()
    assert consents(me["id"]) == [("terms", legal.TERMS_VERSION, None)]


def test_a_booking_needs_the_booking_policy(client, stay):  # noqa: F811
    assert book(client, stay, accept_terms=False).status_code == 422
    booking = book(client, stay).json()
    me = client.get(f"{API}/me", headers=stay["me"]).json()
    assert ("booking", legal.BOOKING_VERSION, booking["id"]) in consents(me["id"])
    exported = client.get(f"{API}/me/export", headers=stay["me"]).json()
    assert {c["kind"] for c in exported["consents"]} == {"terms", "booking"}
