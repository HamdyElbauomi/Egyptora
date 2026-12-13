"""Feature A10 · Activity log (SEC-014). Owner: Person 1 (shared).

Who did what to what, newest first: approvals, suspensions, flags, booking decisions, refunds, SQL fixes, price
changes, and every other admin or company change. Read-only: rows can't be edited or deleted.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import AuditEvent
from app.core.database import get_db
from app.core.deps import require_role
from app.core.pagination import Page, PageParams, paginate_rows
from app.modules.accounts.models import User

router = APIRouter(
    prefix="/admin/audit", tags=["A10 · Admin activity log"], dependencies=[Depends(require_role("admin"))]
)


class AuditEventOut(BaseModel):
    id: int
    created_at: datetime
    actor_id: int | None
    actor_name: str | None
    actor_email: str | None
    actor_role: str | None
    action: str
    target_type: str | None
    target_id: int | None
    before: dict | None
    after: dict | None
    request_id: str | None


@router.get("", response_model=Page[AuditEventOut])
def activity_log(
    action: str | None = Query(None, description='Starts with, e.g. "booking." or "company.suspend"'),
    target_type: str | None = Query(None, description="company, offer, booking, payment, nl_query, job..."),
    target_id: int | None = None,
    actor_id: int | None = None,
    params: PageParams = Depends(),
    db: Session = Depends(get_db),
) -> Page[AuditEventOut]:
    """Why: disputes and incidents ("who suspended this company?", "who cancelled this paid booking?").
    Newest first; filter by action, target or actor."""
    stmt = (
        select(AuditEvent, User.name, User.email)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
    )
    if action:
        stmt = stmt.where(AuditEvent.action.startswith(action, autoescape=True))
    if target_type:
        stmt = stmt.where(AuditEvent.target_type == target_type)
    if target_id is not None:
        stmt = stmt.where(AuditEvent.target_id == target_id)
    if actor_id is not None:
        stmt = stmt.where(AuditEvent.actor_user_id == actor_id)
    rows, total = paginate_rows(db, stmt, params)
    return Page(
        data=[
            AuditEventOut(
                id=e.id,
                created_at=e.created_at,
                actor_id=e.actor_user_id,
                actor_name=name,
                actor_email=email,
                actor_role=e.actor_role,
                action=e.action,
                target_type=e.target_type,
                target_id=e.target_id,
                before=e.before,
                after=e.after,
                request_id=e.request_id,
            )  # fmt: skip
            for e, name, email in rows
        ],
        page=params.page,
        limit=params.limit,
        total=total,
    )
