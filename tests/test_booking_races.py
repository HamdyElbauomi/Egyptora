"""BE-003: two requests for the same booking at the same moment end in a valid state.

Each test plays the request that got there first in one database session: it locks the booking (or settles the
payment) but has not committed yet. The competing change runs in another thread with its own session. It must
wait for the lock and then see the new status. Without the locks it would read the old status and both would
"win" (the last commit decides)."""

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from app.core.database import SessionLocal
from app.modules.bookings import service as bookings
from app.modules.payments.models import Payment
from app.modules.payments.service import settle
from tests.conftest import API
from tests.test_bookings import confirmed, stay  # noqa: F401  pytest fixture and helper
from tests.test_offers import company, hotel  # noqa: F401  pytest fixtures
from tests.test_trips import admin  # noqa: F401  pytest fixture

WAIT = 20  # seconds; far longer than any of these requests


class Background:
    """Runs one competing request in a thread, in its own database session."""

    def __init__(self, fn: Callable):
        self.out: dict = {}
        self.thread = threading.Thread(target=self._run, args=(fn,), daemon=True)
        self.thread.start()

    def _run(self, fn: Callable) -> None:
        with SessionLocal() as db:
            try:
                self.out["value"] = fn(db)
                db.commit()
            except Exception as exc:  # noqa: BLE001  handed to the test
                db.rollback()
                self.out["error"] = exc

    def still_waiting(self, after: float = 0.5) -> bool:
        time.sleep(after)
        return self.thread.is_alive()

    def result(self):
        self.thread.join(timeout=WAIT)
        assert not self.thread.is_alive(), "the competing request never finished"
        if "error" in self.out:
            raise self.out["error"]
        return self.out["value"]


@contextmanager
def first_request() -> Iterator:
    """The request that got there first. Always rolled back and closed, so a failing check can't leave a lock
    behind (that would make the next test hang instead of failing)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


def start_payment(client, stay) -> tuple[int, int]:  # noqa: F811
    booking = confirmed(client, stay)
    payment = client.post(f"{API}/bookings/{booking['id']}/pay", headers=stay["me"]).json()
    return booking["id"], payment["id"]


def payment_succeeds(payment_id: int, txn_id: str | None = None) -> Callable:
    return lambda db: settle(db, db.get(Payment, payment_id), True, txn_id=txn_id)


def test_payment_arriving_while_the_traveler_cancels_is_refunded(client, stay):  # noqa: F811
    booking_id, payment_id = start_payment(client, stay)
    with first_request() as first:
        booking = bookings.load_booking(first, booking_id, lock=True)  # the traveler's cancel holds the row
        callback = Background(payment_succeeds(payment_id))
        assert callback.still_waiting()  # it waits instead of reading "confirmed"
        bookings.cancel(first, booking, "plans changed", accept_no_refund=False)
        first.commit()
    assert callback.result() == "refunded"  # it saw "cancelled": the money goes back, the booking stays cancelled
    final = client.get(f"{API}/bookings/{booking_id}", headers=stay["me"]).json()
    assert final["status"] == "cancelled" and [p["status"] for p in final["payments"]] == ["refunded"]


def test_company_reject_while_the_payment_settles_waits_and_then_refuses(client, stay):  # noqa: F811
    booking_id, payment_id = start_payment(client, stay)

    def company_rejects(db):
        bookings.reject(bookings.load_booking(db, booking_id, lock=True), "no rooms")

    with first_request() as first:
        assert payment_succeeds(payment_id)(first) == "paid"  # holds the booking and payment locks
        reject = Background(company_rejects)
        assert reject.still_waiting()
        first.commit()
    try:
        reject.result()
        raise AssertionError("a paid booking was rejected")
    except HTTPException as exc:  # it saw "paid": rejecting a paid booking is a 409
        assert exc.status_code == 409
    assert client.get(f"{API}/bookings/{booking_id}", headers=stay["me"]).json()["status"] == "paid"


def test_the_same_callback_twice_at_once_settles_once(client, stay):  # noqa: F811
    _, payment_id = start_payment(client, stay)
    with first_request() as first:
        assert payment_succeeds(payment_id, "1")(first) == "paid"
        repeat = Background(payment_succeeds(payment_id, "1"))
        assert repeat.still_waiting()
        first.commit()
    assert repeat.result() == "ignored"


def test_many_requests_at_once_over_http_end_valid(client, stay):  # noqa: F811
    """Confirm, reject and cancel fired together through the API: never a 500, and the final status matches the
    requests that succeeded."""
    booking = client.post(
        f"{API}/bookings",
        json={
            "offer_id": stay["offer"]["id"],
            "check_in": "2027-03-01",
            "nights": 2,
            "rooms": 1,
            "guest_name": "Race Test",
            "guest_phone": "+20 100 000 0000",
            "accept_terms": True,
        },  # fmt: skip
        headers=stay["me"],
    ).json()
    calls = [
        (f"{API}/company/bookings/{booking['id']}/confirm", stay["seller"], None),
        (f"{API}/company/bookings/{booking['id']}/reject", stay["seller"], {"reason": "Full on those dates"}),
        (f"{API}/bookings/{booking['id']}/cancel", stay["me"], {}),
    ] * 3
    codes: list[int] = []

    def send(url, headers, body):
        codes.append(client.post(url, headers=headers, json=body).status_code)

    threads = [threading.Thread(target=send, args=call) for call in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=WAIT)
    final = client.get(f"{API}/bookings/{booking['id']}", headers=stay["me"]).json()["status"]
    assert set(codes) <= {200, 409}, codes  # never a 500 from two writers
    # pending → confirmed is one success; a reject or cancel may follow it (two); or one of them wins straight away
    expected = {"confirmed": {1}, "rejected": {1, 2}, "cancelled": {1, 2}}
    assert codes.count(200) in expected[final], (final, codes)
