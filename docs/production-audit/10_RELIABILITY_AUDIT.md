# 10 — Reliability Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main a4fde09 · these documents change no application code.

Scope: failure handling, health checks, timeouts, retries, background work, graceful shutdown.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 4 | 1 | 0 | 5 | 1 | 0 | 1 |

**Category score: 42 / 100.** Model and email failures do not break requests (fallbacks, caught exceptions). Loses points for a health check that ignores the DB (REL-001), no error handler/request ids (REL-002), no background jobs (REL-005), lost emails (REL-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| REL-001 | Health check does not check the database or dependencies | Medium | Yes | Confirmed | Small | Open |
| REL-002 | No global error handling or consistent error format for unexpected errors | Medium | No | Confirmed | Small | Open |
| REL-003 | No graceful shutdown/production server configuration | Low | No | Confirmed | Small | Open |
| REL-004 | Email delivery has no retry and failures are only logged | Medium | No | Confirmed | Medium | Open |
| REL-005 | No background job runner | Medium | No | Confirmed | Medium | Open |

## Findings

### REL-001 — Health check does not check the database or dependencies

| Field | Value |
|---|---|
| Issue ID | REL-001 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 5 |

- **Location:** app/main.py:101-103
- **Current behavior:** GET /health always returns 200 with `ai_mock`; it does not touch the database. There is no readiness endpoint.
- **Expected behavior:** Liveness (process up) and readiness (DB reachable, migrations at head) endpoints for the load balancer.
- **Evidence:** `return {"status": "ok", "ai_mock": settings.ai_mock}`.
- **Reproduction steps:** Stop PostgreSQL; /health still returns 200.
- **Root cause:** Minimal endpoint.
- **Impact:** Load balancer keeps sending traffic to instances that cannot serve.
- **Recommended fix:** Add /health/ready with `SELECT 1` and alembic head check; keep /health for liveness; drop config details from the response.
- **Acceptance criteria:** With DB down, /health/ready returns 503.
- **Verification method:** Integration test.

### REL-002 — No global error handling or consistent error format for unexpected errors

| Field | Value |
|---|---|
| Issue ID | REL-002 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | OBS-001 |
| Remediation phase | 5 |

- **Location:** app/main.py (no exception handlers)
- **Current behavior:** Unhandled exceptions return a plain 'Internal Server Error' and are only printed by uvicorn; no correlation id is returned to the client.
- **Expected behavior:** A handler that logs with a request id and returns a JSON error with that id.
- **Evidence:** No add_exception_handler in app/.
- **Reproduction steps:** Trigger BE-001 → plain text 500.
- **Root cause:** Not configured.
- **Impact:** Hard support/debugging.
- **Recommended fix:** Add middleware for request ids and a generic exception handler (OBS-001).
- **Acceptance criteria:** 500 responses contain a request id found in logs.
- **Verification method:** Test with a route that raises.

### REL-003 — No graceful shutdown/production server configuration

| Field | Value |
|---|---|
| Issue ID | REL-003 |
| Category | Reliability |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | DEV-001 |
| Remediation phase | 7 |

- **Location:** Repository (no Dockerfile, no gunicorn/uvicorn worker settings)
- **Current behavior:** How the API is started in production (workers, timeouts, graceful shutdown on SIGTERM) is undefined.
- **Expected behavior:** Documented server command with workers, keep-alive and graceful timeout matching the load balancer.
- **Evidence:** No Dockerfile/Procfile.
- **Reproduction steps:** N/A
- **Root cause:** Not deployed yet.
- **Impact:** Dropped requests during deploys.
- **Recommended fix:** Add a Dockerfile with `uvicorn --workers N --timeout-graceful-shutdown` (or gunicorn + uvicorn workers).
- **Acceptance criteria:** Rolling deploy drops no requests.
- **Verification method:** Staging deploy test.

### REL-004 — Email delivery has no retry and failures are only logged

| Field | Value |
|---|---|
| Issue ID | REL-004 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | BE-005 |
| Remediation phase | 5 |

- **Location:** app/core/mailer.py:28-45
- **Current behavior:** Errors are caught and logged at WARNING; the email is lost. Logging is not configured (OBS-001), so even that warning may be lost.
- **Expected behavior:** Queued email with retries and a dead-letter record.
- **Evidence:** `except (OSError, smtplib.SMTPException) as exc: log.warning(...)`.
- **Reproduction steps:** Use an unreachable SMTP host.
- **Root cause:** No queue.
- **Impact:** Travelers and companies miss booking updates.
- **Recommended fix:** Outbox table or SQS + worker with SES (AWS-006).
- **Acceptance criteria:** Failed emails retried and visible to admins.
- **Verification method:** Tests with a failing transport.

### REL-005 — No background job runner

| Field | Value |
|---|---|
| Issue ID | REL-005 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | None |
| Remediation phase | 5 |

- **Location:** Repository (no scheduler/worker)
- **Current behavior:** Time-based work (booking expiry BL-002, retention DB-005, price alerts, re-indexing AI-006, email retries REL-004) has nowhere to run.
- **Expected behavior:** A scheduler/worker (e.g. EventBridge Scheduler + ECS task, or Celery/RQ).
- **Evidence:** No worker entry point.
- **Reproduction steps:** N/A
- **Root cause:** Not needed until now.
- **Impact:** Several features cannot be completed correctly.
- **Recommended fix:** Add one worker process and a small job framework.
- **Acceptance criteria:** Jobs run on schedule in staging.
- **Verification method:** Job tests.
