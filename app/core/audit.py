"""Audit trail of admin and company actions (SEC-014). Owner: Person 1 (shared).

Who did what, to what, and when, for disputes and incidents: "who suspended this company?", "who cancelled this
paid booking, and what was it before?".

- audit(db, user, "company.suspend", "company", 7, before=..., after=...) adds a row in the caller's transaction,
  so it is saved exactly when the change is. The important actions call it with before/after values.
- Every other successful admin or company write (POST/PUT/PATCH/DELETE under /admin or /company) gets a row
  anyway, from the AuditWrites middleware: actor, route and the id in the path, without before/after.
- Rows are append-only: a database trigger refuses UPDATE and DELETE (only the actor id may become NULL when a
  user account is deleted, and rows older than 2 years may be deleted: the retention period, PRIV-004).
  Each row is also written as a log line ({"event": "audit"}) for CloudWatch.
- The admin reads them at GET /admin/audit (Admin → Activity log).

Values are ids, statuses, prices and reasons the staff typed: no traveler names, emails or phone numbers.
"""

import logging
from contextvars import ContextVar
from datetime import datetime

from sqlalchemy import DDL, BigInteger, DateTime, ForeignKey, Index, String, event, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column
from starlette.concurrency import run_in_threadpool

from app.core.database import Base, IdMixin, SessionLocal
from app.core.logs import request_id, route_path

log = logging.getLogger("egyptora.audit")

WRITES = {"POST", "PUT", "PATCH", "DELETE"}
AUDITED_PREFIXES = ("/api/v1/admin", "/api/v1/company")

# Per request: who is acting (set by require_role) and whether a detailed row was written. A dict, so changes made
# in the threadpool (sync routes and dependencies run there with a copy of the context) are seen by the middleware.
_request: ContextVar[dict | None] = ContextVar("audit_request", default=None)


class AuditEvent(IdMixin, Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_target", "target_type", "target_id"),)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_role: Mapped[str | None] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(120), index=True)
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[int | None] = mapped_column(BigInteger)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    request_id: Mapped[str | None] = mapped_column(String(64))


# Append-only, also on databases built with create_all (tests). The migration creates the same trigger.
APPEND_ONLY_SQL = """
CREATE OR REPLACE FUNCTION audit_events_append_only() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' AND OLD.created_at < now() - interval '2 years' THEN
        RETURN OLD;  -- the retention period has passed (PRIV-004)
    END IF;
    RAISE EXCEPTION 'audit_events is append-only';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER audit_events_no_delete BEFORE DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION audit_events_append_only();
CREATE TRIGGER audit_events_no_update
    BEFORE UPDATE OF created_at, actor_role, action, target_type, target_id, before, after, request_id
    ON audit_events FOR EACH ROW EXECUTE FUNCTION audit_events_append_only();
"""
event.listen(AuditEvent.__table__, "after_create", DDL(APPEND_ONLY_SQL))


def note_actor(user) -> None:
    """Called by require_role(): remembers who is acting in this request."""
    state = _request.get()
    if state is not None:
        state["actor"] = (user.id, user.role)


def audit(db: Session, user, action: str, target_type: str | None = None, target_id: int | None = None, *,
          before: dict | None = None, after: dict | None = None) -> None:  # fmt: skip
    """Adds an audit row in the caller's transaction (commit with the change). user=None: the request's actor
    (routers that check the role once for all their routes)."""
    state = _request.get()
    actor_id, role = (user.id, user.role) if user else ((state or {}).get("actor") or (None, None))
    db.add(_row(actor_id, role, action, target_type, target_id, before, after))
    if state is not None:
        state["recorded"] = True


def _row(actor_id, role, action, target_type, target_id, before, after) -> AuditEvent:
    log.info("audit", extra={"event": "audit", "action": action, "actor_id": actor_id, "target_type": target_type,
                             "target_id": target_id})  # fmt: skip
    return AuditEvent(actor_user_id=actor_id, actor_role=role, action=action, target_type=target_type,
                      target_id=target_id, before=before, after=after, request_id=request_id.get())  # fmt: skip


def _target(scope) -> tuple[str | None, int | None]:
    """The first "<thing>_id" in the path: /admin/companies/{company_id}/approve → ("company", 7)."""
    for name, value in (scope.get("path_params") or {}).items():
        if name.endswith("_id") and str(value).isdigit():
            return name[:-3], int(value)
    return None, None


def _write_generic(actor: tuple[int, str], action: str, target: tuple[str | None, int | None]) -> None:
    with SessionLocal() as db:
        db.add(_row(actor[0], actor[1], action, target[0], target[1], None, None))
        db.commit()


class AuditWrites:
    """Pure ASGI middleware: a row for every successful admin/company write that didn't write a detailed one."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or scope.get("method") not in WRITES or not path.startswith(AUDITED_PREFIXES):
            await self.app(scope, receive, send)
            return
        state: dict = {"actor": None, "recorded": False}
        token = _request.set(state)
        status = 500

        async def watch(message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch)
        finally:
            _request.reset(token)
        if status < 400 and state["actor"] and not state["recorded"]:
            action = f"{scope['method']} {route_path(scope)}"
            try:
                await run_in_threadpool(_write_generic, state["actor"], action, _target(scope))
            except Exception:  # the change is made; a missing audit row must not turn it into an error
                log.exception("could not write the audit row", extra={"action": action})
