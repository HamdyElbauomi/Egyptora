"""REL-005: the jobs table and the worker: retries with growing pauses, failed jobs kept, no job run twice at once,
dead workers' jobs requeued, periodic jobs queued once per period, and the periodic jobs themselves."""

import threading
import time
from datetime import timedelta

import pytest
from sqlalchemy import delete, select, update

from app.core import clock, jobs, mailer
from app.core.database import SessionLocal
from app.core.jobs import Job, JobSchedule
from app.jobs import PERIODIC
from app.modules.ai_quality.models import NLQuery
from scripts import worker
from tests.test_booking_expiry import later, status_of  # noqa: F401  (fixture and helper)
from tests.test_bookings import book, stay  # noqa: F401  (fixture and helper)
from tests.test_offers import company, hotel  # noqa: F401  (fixtures)
from tests.test_trips import admin  # noqa: F401  (fixture)


@pytest.fixture(autouse=True)
def empty_queue():
    def wipe():
        with SessionLocal() as db:
            db.execute(delete(Job))
            db.execute(delete(JobSchedule))
            db.commit()

    wipe()
    yield
    wipe()


@pytest.fixture
def calls(monkeypatch):
    """A test job kind: records its payloads, fails while payload["fail"] says so."""
    seen: list[dict] = []

    def run(payload: dict) -> None:
        seen.append(payload)
        if payload.get("fail"):
            raise RuntimeError("mail server down")

    monkeypatch.setitem(jobs.HANDLERS, "test.record", run)
    return seen


def add(kind="test.record", payload=None, **options) -> int:
    with SessionLocal() as db:
        job = jobs.enqueue(db, kind, payload, **options)
        db.commit()
        return job.id


def get(job_id: int) -> Job:
    with SessionLocal() as db:
        return db.get(Job, job_id)


def test_a_queued_job_runs_once(calls):
    job_id = add(payload={"booking_id": 7})
    assert jobs.run_one() is True and calls == [{"booking_id": 7}]
    job = get(job_id)
    assert (job.status, job.attempts, job.last_error) == ("done", 1, None) and job.finished_at is not None
    assert jobs.run_one() is False and len(calls) == 1


def test_a_job_waits_until_it_is_due(calls):
    add(payload={}, delay=timedelta(minutes=5))
    assert jobs.run_one() is False and calls == []


def test_a_failing_job_is_retried_with_growing_pauses_then_kept_as_failed(calls, monkeypatch):
    job_id = add(payload={"fail": True}, max_attempts=3)
    pauses = []
    for attempt in (1, 2, 3):
        before = clock.now()
        assert jobs.run_one() is True
        job = get(job_id)
        assert job.attempts == attempt and job.last_error == "RuntimeError: mail server down"
        if attempt < 3:
            assert job.status == "queued"
            pauses.append(round((job.run_at - before).total_seconds() / 30))
            with SessionLocal() as db:  # skip the pause
                db.execute(update(Job).where(Job.id == job_id).values(run_at=clock.now()))
                db.commit()
    assert pauses == [1, 4]  # 30 s, then 2 minutes
    assert get(job_id).status == "failed" and jobs.run_one() is False


def test_an_unknown_kind_fails_instead_of_looping(calls):
    job_id = add(kind="test.nobody", max_attempts=1)
    jobs.run_one()
    assert get(job_id).status == "failed" and "no handler" in get(job_id).last_error


def test_two_workers_never_take_the_same_job(calls):
    first, second = add(payload={"n": 1}), add(payload={"n": 2})
    with SessionLocal() as holder:  # another worker is busy claiming the first job
        holder.scalar(select(Job).where(Job.id == first).with_for_update())
        with SessionLocal() as db:
            taken = jobs.claim(db)
        assert taken.id == second
        holder.rollback()


def test_jobs_left_running_by_a_dead_worker_are_requeued(calls):
    job_id = add(payload={})
    with SessionLocal() as db:
        db.execute(update(Job).values(status="running", locked_at=clock.now() - timedelta(minutes=11)))
        db.commit()
        assert jobs.requeue_stale(db) == 1
    assert get(job_id).status == "queued" and jobs.run_one() and calls == [{}]


def test_each_periodic_job_is_queued_once_per_period():
    with SessionLocal() as db:
        assert sorted(jobs.queue_periodic(db, PERIODIC)) == sorted(PERIODIC)
        assert jobs.queue_periodic(db, PERIODIC) == []  # a second worker in the same period gets nothing
        db.execute(update(JobSchedule).where(JobSchedule.name == "bookings.expire").values(next_run_at=clock.now()))
        db.commit()
        assert jobs.queue_periodic(db, PERIODIC) == ["bookings.expire"]
        assert db.query(Job).filter_by(kind="bookings.expire").count() == 2


def test_the_expiry_job_expires_bookings_and_emails_both_sides(client, stay, later):  # noqa: F811
    booking = book(client, stay).json()
    later(hours=25)
    mailer.outbox.clear()
    add(kind="bookings.expire")
    assert jobs.run_one()
    mine = {m.subject.split(":")[0] for m in mailer.outbox if m.subject.endswith(f"Booking #{booking['id']}")}
    assert mine == {"Booking expired", "Booking request expired"}  # (older tests' bookings expire too)
    assert status_of(client, stay, booking["id"])["status"] == "expired"


def test_the_daily_cleanup_keeps_failed_jobs_and_recent_questions():
    old = clock.now() - timedelta(days=200)
    with SessionLocal() as db:
        db.add_all([
            Job(kind="x", payload={}, status="done", run_at=old, finished_at=old),
            Job(kind="y", payload={}, status="failed", run_at=old, finished_at=old),
            NLQuery(question="old question", created_at=old),
            NLQuery(question="new question"),
        ])  # fmt: skip
        db.commit()
    add(kind="cleanup.daily")
    assert jobs.run_one()
    with SessionLocal() as db:
        assert {j.kind for j in db.scalars(select(Job))} == {"y", "cleanup.daily"}
        questions = set(db.scalars(select(NLQuery.question)))
        assert "old question" not in questions and "new question" in questions


def test_the_worker_runs_jobs_and_stops_cleanly(calls, monkeypatch):
    monkeypatch.setattr(worker.settings, "worker_poll_seconds", 0.05)
    stop = threading.Event()
    thread = threading.Thread(target=worker.main, args=(stop,))
    thread.start()
    job_id = add(payload={"n": 1})
    for _ in range(100):
        if get(job_id).status == "done":
            break
        time.sleep(0.05)
    stop.set()
    thread.join(timeout=5)
    assert not thread.is_alive() and get(job_id).status == "done"
    with SessionLocal() as db:  # its first housekeeping queued the periodic jobs
        assert {s.name for s in db.scalars(select(JobSchedule))} == set(PERIODIC)
