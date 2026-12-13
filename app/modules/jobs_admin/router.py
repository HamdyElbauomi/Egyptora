"""Feature A1 · Background jobs that failed for good (REL-004). Owner: Person 1 (shared).

An email the mail server kept refusing, or any other job that used up its retries, is listed here with its error.
The admin retries it (the mail server works again) or dismisses it (the address is wrong, it no longer matters).
Email text is never shown: it can hold reset links.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import audit
from app.core.database import get_db
from app.core.deps import require_role
from app.core.jobs import Job
from app.core.mailer import EMAIL_JOB

router = APIRouter(prefix="/admin/jobs", tags=["A1 · Admin overview"], dependencies=[Depends(require_role("admin"))])


class FailedJobOut(BaseModel):
    id: int
    kind: str
    what: str  # e.g. "booking.paid email to sara@example.com"
    attempts: int
    last_error: str | None
    created_at: datetime
    failed_at: datetime | None


def describe(job: Job) -> str:
    payload = job.payload or {}
    if job.kind == EMAIL_JOB and payload.get("to"):
        return f"{payload.get('template', 'email')} email to {payload['to']}: {payload.get('subject', '')}"
    return job.kind


def failed_job(db: Session, job_id: int) -> Job:
    job = db.get(Job, job_id, with_for_update=True)
    if job is None or job.status != "failed":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No failed job with that id")
    return job


@router.get("/failed", response_model=list[FailedJobOut])
def failed_jobs(db: Session = Depends(get_db)) -> list[FailedJobOut]:
    """Why: these jobs used up their retries (an email the mail server kept refusing...). Oldest first.
    Then: POST /admin/jobs/{id}/retry once the cause is fixed, or /dismiss."""
    jobs = db.scalars(select(Job).where(Job.status == "failed").order_by(Job.created_at, Job.id).limit(200))
    return [
        FailedJobOut(
            id=j.id,
            kind=j.kind,
            what=describe(j),
            attempts=j.attempts,
            last_error=j.last_error,
            created_at=j.created_at,
            failed_at=j.finished_at,
        )  # fmt: skip
        for j in jobs
    ]


@router.post("/{job_id}/retry", response_model=FailedJobOut)
def retry_job(job_id: int, db: Session = Depends(get_db)) -> FailedJobOut:
    """Why: the cause is fixed (the mail server works again). The worker runs it now, with a fresh set of retries."""
    job = failed_job(db, job_id)
    job.status, job.attempts, job.run_at, job.finished_at = "queued", 0, clock.now(), None
    audit(db, None, "job.retry", "job", job.id, before={"status": "failed"}, after={"status": "queued"})
    db.commit()
    return FailedJobOut(id=job.id, kind=job.kind, what=describe(job), attempts=0, last_error=job.last_error,
                        created_at=job.created_at, failed_at=None)  # fmt: skip


@router.post("/{job_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_job(job_id: int, db: Session = Depends(get_db)) -> Response:
    """Why: it no longer matters (a wrong address, an old booking). Deletes it, with its email text."""
    job = failed_job(db, job_id)
    audit(db, None, "job.dismiss", "job", job.id, before={"status": "failed", "kind": job.kind}, after=None)
    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
