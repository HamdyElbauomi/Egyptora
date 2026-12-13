"""Background jobs (REL-005). Owner: Person 1 (shared).

Work that must not run inside a request, or must happen even when nobody uses the site, goes in the `jobs` table
and a separate worker process runs it:

    python -m scripts.worker

- enqueue(db, kind, payload) adds a job in the caller's transaction: it exists only if the change that needed it
  was committed (an email about a booking that rolled back is never sent).
- The worker claims one due job at a time with SELECT ... FOR UPDATE SKIP LOCKED, so any number of workers can run
  side by side and a job is never run twice at once.
- A job that raises is retried with a growing pause (30 s, 2 min, 8 min, 32 min...) up to max_attempts, then
  marked failed and kept, with its error, for the admin to see and retry.
- A job left "running" by a worker that died is put back in the queue after STALE_AFTER.
- Periodic work (expire overdue bookings, clean-ups) is listed in app/jobs.py. Each period exactly one worker wins
  the job_schedules row and queues it as a normal job.

Handlers take the job's payload (plain JSON) and open their own database sessions; they must be safe to run again
(a retry can follow a half-done attempt).
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import DateTime, Index, Integer, String, Text, select, update
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core import clock
from app.core.database import Base, CreatedAtMixin, IdMixin, SessionLocal

log = logging.getLogger("egyptora.jobs")

JOB_STATUSES = ("queued", "running", "done", "failed")
FIRST_PAUSE = timedelta(seconds=30)
STALE_AFTER = timedelta(minutes=10)

Handler = Callable[[dict], None]
HANDLERS: dict[str, Handler] = {}
PRIVATE_PAYLOADS: set[str] = set()  # kinds whose payload is wiped once done (it holds personal data)


class Job(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_status_run_at", "status", "run_at"),)

    kind: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(10), default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class JobSchedule(Base):
    """When each periodic job is next due. The row is the lock: one worker per period moves it forward."""

    __tablename__ = "job_schedules"

    name: Mapped[str] = mapped_column(String(60), primary_key=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def handler(kind: str) -> Callable[[Handler], Handler]:
    """Registers the function that runs jobs of this kind."""

    def register(fn: Handler) -> Handler:
        HANDLERS[kind] = fn
        return fn

    return register


def enqueue(db: Session, kind: str, payload: dict | None = None, *, delay: timedelta | None = None,
            max_attempts: int = 5) -> Job:  # fmt: skip
    """Adds a job in the caller's transaction (commit to queue it)."""
    job = Job(kind=kind, payload=payload or {}, run_at=clock.now() + (delay or timedelta()), max_attempts=max_attempts)
    db.add(job)
    return job


def pause_after(attempts: int) -> timedelta:
    return FIRST_PAUSE * 4 ** max(attempts - 1, 0)


def claim(db: Session) -> Job | None:
    """Takes the next due job, marks it running and commits, so other workers skip it."""
    job = db.scalar(
        select(Job)
        .where(Job.status == "queued", Job.run_at <= clock.now())
        .order_by(Job.run_at, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is None:
        return None
    job.status, job.attempts, job.locked_at = "running", job.attempts + 1, clock.now()
    db.commit()
    return job


def run_one() -> bool:
    """Runs one due job, if there is one. Returns whether it found one."""
    with SessionLocal() as db:
        job = claim(db)
        if job is None:
            return False
        try:
            run = HANDLERS.get(job.kind)
            if run is None:
                raise LookupError(f"no handler for job kind {job.kind!r}")
            run(dict(job.payload or {}))
        except Exception as exc:
            job.last_error = f"{type(exc).__name__}: {exc}"[:1000]
            if job.attempts >= job.max_attempts:
                job.status, job.finished_at = "failed", clock.now()
                log.error(
                    "job failed for good", extra=_about(job) | {"error": type(exc).__name__, "event": "job.failed"}
                )
            else:
                job.status, job.run_at = "queued", clock.now() + pause_after(job.attempts)
                log.warning("job failed, will retry", extra=_about(job) | {"error": type(exc).__name__})
        else:
            job.status, job.finished_at, job.last_error = "done", clock.now(), None
            if job.kind in PRIVATE_PAYLOADS:
                job.payload = {}
            log.info("job done", extra=_about(job))
        db.commit()
        return True


def _about(job: Job) -> dict:
    return {"job_id": job.id, "kind": job.kind, "attempt": job.attempts}


def requeue_stale(db: Session) -> int:
    """Jobs left running by a worker that died (deploy, crash) go back in the queue."""
    rows = db.execute(
        update(Job)
        .where(Job.status == "running", Job.locked_at < clock.now() - STALE_AFTER)
        .values(status="queued", run_at=clock.now())
        .returning(Job.id)
    ).all()
    db.commit()
    if rows:
        log.warning("requeued stale jobs", extra={"count": len(rows)})
    return len(rows)


def queue_periodic(db: Session, every: dict[str, timedelta]) -> list[str]:
    """Queues each periodic job whose time has come. Safe with many workers: one wins each period."""
    now = clock.now()
    db.execute(insert(JobSchedule).values([{"name": n, "next_run_at": now} for n in every]).on_conflict_do_nothing())
    queued = []
    for name, period in every.items():
        won = db.scalar(
            update(JobSchedule)
            .where(JobSchedule.name == name, JobSchedule.next_run_at <= now)
            .values(next_run_at=now + period)
            .returning(JobSchedule.name)
        )
        if won:
            enqueue(db, name, max_attempts=1)  # the next period runs it again anyway
            queued.append(name)
    db.commit()
    return queued
