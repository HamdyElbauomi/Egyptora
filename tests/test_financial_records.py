"""DB-004: bookings and payments outlive the traveler's account (anonymised), and hotels with bookings stay."""

from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.modules.accounts.models import User
from app.modules.bookings.models import Booking
from app.modules.bookings.service import DELETED_TRAVELER, anonymise_traveler
from app.modules.payments.models import Payment
from tests.conftest import API
from tests.test_bookings import confirmed, pay, stay  # noqa: F401  (fixture and helpers)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin  # noqa: F401  (fixture)


def test_a_deleted_travelers_paid_booking_stays_without_personal_data(client, admin, stay):  # noqa: F811
    booking = confirmed(client, stay, note="Late arrival, call Sara")
    pay(client, stay, booking["id"])
    with SessionLocal() as db:
        user_id = db.get(Booking, booking["id"]).user_id
        assert anonymise_traveler(db, user_id) == 1
        db.execute(delete(User).where(User.id == user_id))
        db.commit()
    with SessionLocal() as db:
        kept = db.get(Booking, booking["id"])
        assert (kept.user_id, kept.guest_name, kept.guest_phone, kept.note) == (None, DELETED_TRAVELER, "-", None)
        assert kept.status == "paid" and kept.total_price == booking["total_price"]
        payment = db.scalar(select(Payment).where(Payment.booking_id == booking["id"]))
        assert payment.user_id is None and payment.status == "succeeded"
    seen = client.get(f"{API}/admin/bookings", headers=admin).json()["data"]
    assert next(b for b in seen if b["id"] == booking["id"])["guest_name"] == DELETED_TRAVELER
    company_view = client.get(f"{API}/company/bookings", headers=stay["seller"])
    assert company_view.status_code == 200 and booking["id"] in [b["id"] for b in company_view.json()["data"]]


def test_a_hotel_with_bookings_cannot_be_deleted(client, admin, stay):  # noqa: F811
    confirmed(client, stay)
    offer_id = stay["offer"]["id"]
    assert client.post(f"{API}/company/offers/{offer_id}/pause", headers=stay["seller"]).status_code == 200
    res = client.delete(f"{API}/admin/hotels/{stay['hotel']['id']}", headers=admin)
    assert res.status_code == 409 and "accounting" in res.json()["detail"]


def test_a_hotel_without_bookings_can_still_be_deleted(client, admin, hotel):  # noqa: F811
    h = hotel("Empty Hotel For Delete")
    assert client.delete(f"{API}/admin/hotels/{h['id']}", headers=admin).status_code == 204
