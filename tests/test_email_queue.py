"""BE-005 / REL-004: requests only queue emails; the worker sends them, retries a failing mail server, and an
email that keeps failing is kept for the admin to retry or dismiss."""

import json
import time

import pytest
from sqlalchemy import delete, select

from app.core import jobs, mailer
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.jobs import Job
from tests.conftest import API
from tests.test_bookings import book, stay  # noqa: F401  (fixture and helper)
from tests.test_log_privacy import FakeSMTP
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin  # noqa: F401  (fixture)


@pytest.fixture(autouse=True)
def empty_queue():
    with SessionLocal() as db:
        db.execute(delete(Job))
        db.commit()


@pytest.fixture
def mail_server(monkeypatch):
    """A fake mail server whose state the test switches: "up", "down" (connection refused) or "slow"."""
    server = {"state": "up", "connections": 0, "sent": []}

    class Server(FakeSMTP):
        def __init__(self, *args, **kwargs):
            server["connections"] += 1
            if server["state"] == "down":
                raise ConnectionRefusedError("mail server down")
            if server["state"] == "slow":
                time.sleep(3)

        def send_message(self, message):
            server["sent"].append((message["To"], message["Subject"]))

    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(mailer.smtplib, "SMTP", Server)
    return server


def email_jobs() -> list[Job]:
    with SessionLocal() as db:
        return list(db.scalars(select(Job).where(Job.kind == "email.send").order_by(Job.id)))


def run_all() -> None:
    while jobs.run_one():
        pass


def test_a_booking_answers_without_waiting_for_the_mail_server(client, stay, mail_server):  # noqa: F811
    mail_server["state"] = "slow"
    started = time.perf_counter()
    assert book(client, stay).status_code == 201
    assert time.perf_counter() - started < 2 and mail_server["connections"] == 0  # nothing sent in the request
    queued = email_jobs()
    assert [j.status for j in queued] == ["queued", "queued"] and {j.payload["template"] for j in queued} == {
        "booking.created"
    }
    mail_server["state"] = "up"
    run_all()
    assert len(mail_server["sent"]) == 2
    assert all(j.status == "done" and j.payload == {} for j in email_jobs())  # the text is wiped once sent


def test_a_failing_mail_server_is_retried_then_the_admin_sees_the_email(client, admin, mail_server):  # noqa: F811
    mail_server["state"] = "down"
    mailer.send_email("sara@example.com", "Paid, you're booked: Booking #9", "secret text", template="booking.paid")
    (job,) = email_jobs()
    with SessionLocal() as db:  # make the retries due at once
        for attempt in range(1, 6):
            jobs.run_one()
            db.expire_all()
            current = db.get(Job, job.id)
            assert current.attempts == attempt
            current.run_at = current.created_at
            db.commit()
    assert email_jobs()[0].status == "failed" and mail_server["connections"] == 5

    failed = client.get(f"{API}/admin/jobs/failed", headers=admin).json()
    assert len(failed) == 1 and failed[0]["attempts"] == 5
    assert failed[0]["what"] == "booking.paid email to sara@example.com: Paid, you're booked: Booking #9"
    assert "ConnectionRefusedError" in failed[0]["last_error"] and "secret text" not in json.dumps(failed)
    attention = client.get(f"{API}/admin/stats", headers=admin).json()["needs_attention"]
    assert attention["failed_jobs"] == 1

    mail_server["state"] = "up"
    retried = client.post(f"{API}/admin/jobs/{job.id}/retry", headers=admin)
    assert retried.status_code == 200 and retried.json()["attempts"] == 0
    run_all()
    assert email_jobs()[0].status == "done" and mail_server["sent"] == [
        ("sara@example.com", "Paid, you're booked: Booking #9")
    ]
    assert client.get(f"{API}/admin/jobs/failed", headers=admin).json() == []
    assert client.post(f"{API}/admin/jobs/{job.id}/retry", headers=admin).status_code == 404  # not failed


def test_the_admin_can_dismiss_a_failed_email(client, admin, mail_server):  # noqa: F811
    with SessionLocal() as db:
        job = jobs.enqueue(db, "email.send", {"to": "x@example.com", "subject": "s", "body": "b"}, max_attempts=1)
        db.commit()
    mail_server["state"] = "down"
    jobs.run_one()
    assert client.post(f"{API}/admin/jobs/{job.id}/dismiss", headers=admin).status_code == 204
    assert email_jobs() == []
    assert client.post(f"{API}/admin/jobs/{job.id}/dismiss", headers=admin).status_code == 404


def test_only_admins_see_failed_jobs(client, stay):  # noqa: F811
    assert client.get(f"{API}/admin/jobs/failed", headers=stay["me"]).status_code == 403


def test_jobs_nobody_runs_show_on_the_overview(client, admin):  # noqa: F811
    from datetime import timedelta

    with SessionLocal() as db:
        jobs.enqueue(db, "bookings.expire", delay=-timedelta(minutes=6))
        db.commit()
    assert client.get(f"{API}/admin/stats", headers=admin).json()["needs_attention"]["late_jobs"] == 1


def test_queueing_never_breaks_the_request(monkeypatch, mail_server):
    def no_database():
        raise OSError("database down")

    monkeypatch.setattr(mailer, "SessionLocal", no_database)
    mailer.send_email("sara@example.com", "Hello", "text", template="t")  # logged, not raised
