# 10 — Reliability Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: failure handling, health checks, timeouts, retries, background work, graceful shutdown.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 4 | 1 | 0 | 5 | 1 | 4 | 0 |

**Category score after Phase 7: 80 / 100** (baseline 42). A readiness check covers the database and migrations (REL-001); unexpected errors answer a JSON 500 with a code that leads to the log line (REL-002); a job worker runs time-based work with retries (REL-005) and emails are retried, with failures shown to the admin (REL-004). Model failures fall back fast (Phase 4). The image's server command sets workers, keep-alive and a graceful stop (REL-003, app side). Loses points until a rolling deploy in staging drops no requests.

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| REL-001 | Health check does not check the database or dependencies | Medium | Yes | Confirmed | Small | Resolved (#68) |
| REL-002 | No global error handling or consistent error format for unexpected errors | Medium | No | Confirmed | Small | Resolved (#67) |
| REL-003 | No graceful shutdown/production server configuration | Low | No | Confirmed | Small | Open (server command and graceful shutdown in #94; rolling-deploy test in Phase 8) |
| REL-004 | Email delivery has no retry and failures are only logged | Medium | No | Confirmed | Medium | Resolved (#71) |
| REL-005 | No background job runner | Medium | No | Confirmed | Medium | Resolved (#70) |

## Findings

### REL-001 — Health check does not check the database or dependencies

| Field | Value |
|---|---|
| Issue ID | REL-001 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | Yes |
| Status | Resolved (#68) |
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

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #68
- **What changed:** app/core/health.py: GET /health is liveness only (`{"status": "ok"}`, nothing about the setup). GET /health/ready runs SELECT 1 and compares alembic_version with the code's migration head, on its own NullPool engine with a 3 s connect and 2 s statement timeout; otherwise 503 with which check failed. A release whose migrations haven't run also stays out of rotation.
- **Verification:** tests/test_health.py (DB unreachable → 503 and /health still 200; no alembic table or an old version → 503; at head → 200; a single migration head). Integration run: a server pointed at a stopped database answers /health 200 and /health/ready 503 `{"database": "down"}`; the live server 200.
- **Remaining risk:** The load balancer must be pointed at /health/ready (AWS-004).


### REL-002 — No global error handling or consistent error format for unexpected errors

| Field | Value |
|---|---|
| Issue ID | REL-002 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#67) |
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

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #67
- **What changed:** app/core/errors.py: a pure ASGI middleware just outside the routes logs any unhandled exception once (traceback, route, request id) and answers a JSON 500 in the usual shape, `{"detail": "... quote code <id>", "request_id": "<id>"}`, without the exception's text. It sits inside CORS, so the browser can read the answer (before, a crash looked like a CORS error in the frontend). The middleware order is fixed and documented.
- **Verification:** tests/test_errors.py: a route that raises gives a 500 whose body, X-Request-ID header, CORS header, error log line and request line share one id, and the exception text (with a password in it) is not sent. Integration run: 0 unhandled errors in both servers.
- **Remaining risk:** None found.


### REL-003 — No graceful shutdown/production server configuration

| Field | Value |
|---|---|
| Issue ID | REL-003 |
| Category | Reliability |
| Severity | Low |
| Release blocker | No |
| Status | Open (server command and graceful shutdown in #94; rolling-deploy test in Phase 8) |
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

#### Phase 7 progress (2026-12-15, main 999da73) — still open

- **Pull request(s):** #94
- **What changed:** The API image runs `uvicorn --workers $WEB_CONCURRENCY --timeout-graceful-shutdown $GRACEFUL_TIMEOUT --timeout-keep-alive 75 --proxy-headers` through `exec`, so uvicorn is PID 1 and gets the platform's SIGTERM. On SIGTERM it stops taking connections and lets requests in flight finish (25 s by default; compose gives the API and worker 30 s). Keep-alive outlives the AWS load balancer's 60 s idle timeout. Client IPs come from X-Forwarded-For only for proxies in FORWARDED_ALLOW_IPS. README lists the three variables; the worker already stops after its current job.
- **Verification:** by hand, a request held 8 s by a slow fake model, SIGTERM at 2 s: the request still answered 200, a new one was refused. CI images job: API and worker exit 0 on SIGTERM and the worker logs "worker stopped". Integration run: the production command answers /health/ready, exits 0 on SIGTERM and both worker processes finish cleanly.
- **Why still open:** the acceptance criterion is a rolling deploy dropping no requests, which needs staging (Phase 8, with AWS-004).

### REL-004 — Email delivery has no retry and failures are only logged

| Field | Value |
|---|---|
| Issue ID | REL-004 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#71) |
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

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #71
- **What changed:** Emails go through the job queue (BE-005): a mail server error makes the job retry (5 attempts over about 45 minutes); after that it is kept as failed. GET /admin/jobs/failed lists them (what, attempts, last error, never the email text) and the admin retries or dismisses each one from a panel on the overview, which also counts them in "Needs your attention". An email's text is wiped from the queue once sent.
- **Verification:** tests/test_email_queue.py (a refusing server: 5 attempts, failed, listed for the admin, retried and sent; dismiss; admins only). Integration run with SMTP pointing at a closed port: 4 emails queued by the requests, retried by the worker (ConnectionRefusedError), then failed and listed; retry 200 → queued; dismiss 204; the overview counted 4 failed.
- **Remaining risk:** Real delivery still needs SMTP/SES settings and domain authentication (AWS-006).


### REL-005 — No background job runner

| Field | Value |
|---|---|
| Issue ID | REL-005 |
| Category | Reliability |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#70) |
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

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #70
- **What changed:** Owner decision: a jobs table in Postgres and a worker process. app/core/jobs.py: `jobs` and `job_schedules` (migration 0019); enqueue() joins the caller's transaction; the worker (`python -m scripts.worker`) claims due jobs with FOR UPDATE SKIP LOCKED (any number of workers), retries a failing job after 30 s, 2, 8 and 32 minutes, keeps it as failed after its last attempt, puts back jobs a dead worker left running, and queues periodic jobs once per period (one worker wins the schedule row). Periodic: `bookings.expire` every 15 minutes (BL-002 emails on time with nobody on the site) and `cleanup.daily` (finished jobs after 14 days, stored searches after 90). SIGTERM finishes the job in hand.
- **Verification:** tests/test_jobs.py (runs once, not before it is due, retry pauses then failed, unknown kind, SKIP LOCKED, stale requeue, once per period, the expiry job end to end with its emails, the clean-up, the worker loop starting and stopping). Integration run: the worker started on the live database, ran both periodic jobs and the queued emails, and stopped cleanly on SIGTERM.
- **Remaining risk:** The worker is a second process to run and watch: the admin overview warns when jobs wait 5+ minutes; on AWS it is its own service (AWS-004).

