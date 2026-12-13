# 25 — Phase 5 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-13 after Phase 5 at main 617befa · these documents change no application code.

## Verdict

**Phase 5 is complete in the app.** Nine of its ten issues are resolved and verified: OBS-001, REL-002, REL-001, OBS-004, REL-005, BE-005, REL-004, OBS-003 and SEC-014. That includes two of its three release blockers (OBS-001, REL-001).

The third blocker, OBS-002, is built in the app (Sentry behind `SENTRY_DSN`, business events, the alarm list). Its acceptance criterion is an alarm firing **in staging**, so it moves to the Phase 8 gates with AWS-008. It also needs a Sentry DSN from the owner.

Every backend and frontend check passes on main (617befa). The integration run with Phases 1–5 together found one gap, fixed before the phase ended (#75). No regression in Phases 1–4. The overall recommendation is still **NOT READY**: 16 open release blockers in Phases 6–8 (privacy, the delivery pipeline, AWS, backups, end-to-end tests) plus the OBS-002 drill.

Owner decisions (2026-12-13): Sentry + CloudWatch for error tracking and alarms; a jobs table in Postgres + a worker process for background work.

Phase 6 has not started.

## Timeline

Merged on 2026-12-13 (UTC).

| Step | PR |
|---|---|
| OBS-001 JSON logs, request ids, one line per request | #66 |
| REL-002 unexpected errors: logged JSON 500 with the request id | #67 |
| REL-001 liveness /health and readiness /health/ready | #68 |
| OBS-004 no personal data in logs | #69 |
| REL-005 Postgres job queue and worker; periodic expiry and clean-up | #70 |
| BE-005 / REL-004 emails through the queue; failed ones for the admin | #71 |
| OBS-002 (app side) Sentry behind SENTRY_DSN; business events; alarm list | #72 |
| OBS-003 answer time and estimated cost per day and feature | #73 |
| SEC-014 append-only audit trail; Activity log page | #74 |
| OBS-004 follow-up: uvicorn access log off (found by the integration run) | #75 |
| Re-audit, integration run repeated, documents updated | #28 (docs) |

## Checks on main 617befa

| Check | Result |
|---|---|
| Backend tests | 529 passed (479 after Phase 4); coverage 96% |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | No new upgrade operations; head is 0021; an empty database upgrades to head |
| pip-audit (requirements.txt, requirements-dev.txt) | No known vulnerabilities (sentry-sdk added) |
| Frontend lint, typecheck, unit tests, build | Pass; 21 tests; JS chunk 677.17 kB |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #66–#75 | `test` and `frontend` passed on every PR |

New migrations: 0019 (jobs, job_schedules), 0020 (ai_usage.answer_ms), 0021 (audit_events with its append-only trigger). On a development machine: `alembic upgrade head`, then run `python -m scripts.worker` next to the API.

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| OBS-001 | #66, #75 | Every request has a log line with request id; app INFO logs visible. | Met | tests/test_logging.py (header, a caller's id kept and a forged one replaced, the request line, app INFO lines carry the id, JSON and text formats, idempotent setup). Integration run (prod settings, 2 workers): 76 JSON request lines, each with its id; a caller's id echoed; a forged id replaced. |
| REL-002 | #67 | 500 responses contain a request id found in logs. | Met | tests/test_errors.py: a route that raises gives a 500 whose body, X-Request-ID header, CORS header, error log line and request line share one id, and the exception text (with a password in it) is not sent. Integration run: 0 unhandled errors in both servers. |
| REL-001 | #68 | With DB down, /health/ready returns 503. | Met | tests/test_health.py (DB unreachable → 503 and /health still 200; no alembic table or an old version → 503; at head → 200; a single migration head). Integration run: a server pointed at a stopped database answers /health 200 and /health/ready 503 `{"database": "down"}`; the live server 200. |
| OBS-004 | #69, #75 (retention of stored searches in #70) | No booking content in prod logs. | Met | tests/test_log_privacy.py (a booking flow logs only templates and domains; an SMTP refusal hides the address; production without SMTP logs nothing of the email; token paths; masking; access log off). Integration run: the share token is in no log line; 0 email addresses in JSON lines and in the worker log; 0 guest names in the demo log. |
| REL-005 | #70 | Jobs run on schedule in staging. | Met | tests/test_jobs.py (runs once, not before it is due, retry pauses then failed, unknown kind, SKIP LOCKED, stale requeue, once per period, the expiry job end to end with its emails, the clean-up, the worker loop starting and stopping). Integration run: the worker started on the live database, ran both periodic jobs and the queued emails, and stopped cleanly on SIGTERM. |
| BE-005 | #71 | Booking endpoints respond without waiting for SMTP; failed emails are retried. | Met | tests/test_email_queue.py: with a mail server that takes 3 s, a booking answers in under 2 s with no SMTP connection; the two emails are queued and the worker sends them. Integration run: 0 emails sent inside requests; 4 queued. |
| REL-004 | #71 | Failed emails retried and visible to admins. | Met | tests/test_email_queue.py (a refusing server: 5 attempts, failed, listed for the admin, retried and sent; dismiss; admins only). Integration run with SMTP pointing at a closed port: 4 emails queued by the requests, retried by the worker (ConnectionRefusedError), then failed and listed; retry 200 → queued; dismiss 204; the overview counted 4 failed. |
| OBS-002 | #72 | Alarm fires in staging when 5xx rate rises. | Not yet: needs staging and a Sentry DSN (Phase 8) | tests/test_monitoring.py (off without a DSN; with a capturing transport an error arrives with the request id and without the email, token, cookie, query or local variables; a booking, a failed payment and an AI fallback emit their event lines). Integration run: Sentry stays off without a DSN; the demo server wrote booking, payment and audit events. |
| OBS-003 | #73 (with #59, AI-001) | Daily usage report per feature. | Met | tests/test_ai_usage.py (average time, cost with and without prices, the JSON setting). Browser: the usage tab with a priced model. Integration run: the usage endpoint answers with no cost when no prices are set. |
| SEC-014 | #74 | Each listed action produces an audit row with actor, target, before/after. | Met | tests/test_audit.py (approval and suspension, price change, flag and unflag, booking confirm, reject and admin cancel of a paid booking, generic rows, nothing for failed or traveler requests, UPDATE/DELETE refused, the admin list, filters and 403). Integration run: rows for the staff actions on both servers; DELETE refused (append-only). |

## Working together

The integration run from Phases 1–4, repeated with Phase 5 checks. Production settings, both servers on 2 workers, scratch databases migrated from empty. SMTP points at a closed port, so every email fails.

| Check (live server) | Result |
|---|---|
| X-Request-ID made / a caller's kept / a forged one (with a tab) | 32-character id / `e2e-check-123` / replaced (32 characters) |
| JSON request lines, with a request id | 76 (75 with a generated id; one carried the caller's) |
| A request line | `{"method": "GET", "path": "/api/v1/cities", "status": 200, "ms": …}` |
| `/health`, `/health/ready` | `{"status":"ok"}`, 200 |
| A server whose database is down: `/health`, `/health/ready` | 200, 503 `{"database": "down", "migrations": "unknown"}` |
| A share token requested: in any log line / route pattern logged | 0 / `/api/v1/shared/{token}` |
| Email addresses in JSON lines / in the worker log | 0 / 0 (4 lines with template and domain) |
| Emails sent inside requests / queued | 0 / 4 |
| Worker: started, stopped on SIGTERM | 1, 1 |
| Periodic jobs | 2 schedules; `bookings.expire` and `cleanup.daily` done |
| Emails after one attempt | queued, attempt 1, ConnectionRefusedError |
| After the last attempt: failed emails the admin sees / overview counts | 4 / failed 4, late 0 |
| Admin retries one / dismisses one | 200 → queued / 204, row gone |
| Audit rows / GET /admin/audit (admin, traveler) / `DELETE FROM audit_events` | job.retry, job.dismiss / 2 rows, 403 / refused: append-only |
| Sentry without a DSN | off (no "error tracking on" line) |
| Model usage cost with no prices | none |
| Unhandled errors / responses with status 500, live and demo | 0 / 0 |

| Check (demo server) | Result |
|---|---|
| Audit rows | booking.confirm 2, booking.cancel 2, offer.update 1, the admin's review analysis 1 |
| Business events in the log | booking.created 4, confirmed 2, paid 1, expired 1, cancelled_by_company 1, cancelled_by_admin 1, payment.succeeded 1, audit 6 |
| Guest names / emails in JSON lines | 0 / 0 |

Every Phase 1–4 check gave the same result as in the Phase 4 run, with two expected differences:
- "email sending failed during requests" is now 0, because emails are queued.
- The fallback and 500 counts are read from the JSON lines, because uvicorn's access log is off.

## Regressions and gaps found during Phase 5

1. **A share token in the server log (fixed in #75).** The integration run requested `/api/v1/shared/<token>` and found the token in uvicorn's own access log. That log prints raw paths and query strings whenever the server is started without `--no-access-log`. The README asked for the flag, but nothing enforced it. The app now switches that logger off; its own request line (route pattern, no query) replaces it.
2. **Middleware order (fixed in #67).** The public-cache hook was registered after the request-id middleware, so it was the outermost one. The order is now fixed and documented, and a 500 carries CORS headers, so the frontend can read it.
3. **Points checked where the fixes meet:**
   - The email queue joins no request transaction, so an email is queued only after the booking change commits.
   - Queueing an email can't break a request, even with the database down.
   - The emails' text is wiped from the queue once sent.
   - Audit rows are written with the change they record; a generic row is added only when no detailed one was.
   - A job's error is logged by class only.
   - Sentry gets no local variables or bodies.
   - sentry-sdk 3 no longer turns ERROR logs into events by default, so the logging integration is set explicitly (found while testing #72).

## Remaining risks before launch (outside Phase 5)

- **OBS-002:** create the Sentry project and set `SENTRY_DSN` (and `SENTRY_RELEASE`) for the API and the worker. In Phase 8, create the CloudWatch metric filters and alarms listed in docs/operations/MONITORING.md and run the 5xx drill on staging.
- **Run the worker as its own service**, and point the load balancer at `/health/ready` (AWS-004).
- **Real email:** SES with domain authentication (AWS-006). Until then emails are queued, retried and listed for the admin.
- **Retention** of accounts, bookings, files and the audit trail (PRIV-004, Phase 6).
- **REL-003** (graceful shutdown of the API, production server settings) is open and goes with DEV-001.

## Issue details

### OBS-001 — Logging is not configured; no structured logs or request ids

- **Pull request(s):** #66, #75
- **What changed:** app/core/logs.py: setup_logging() sends every `egyptora.*` logger to stdout at LOG_LEVEL (INFO), as JSON lines in production (LOG_FORMAT=auto) and readable text in development. A pure ASGI middleware gives each request an id (the caller's X-Request-ID when it is 8–64 safe characters, else a new one), returns it in the X-Request-ID header (exposed through CORS), puts it on every log line written during the request, and writes one `request` line per request: method, route pattern, status, milliseconds (no query string; /health probes skipped). #75 switched off uvicorn's own access log, which the integration run caught printing a share token.
- **Verification:** tests/test_logging.py (header, a caller's id kept and a forged one replaced, the request line, app INFO lines carry the id, JSON and text formats, idempotent setup). Integration run (prod settings, 2 workers): 76 JSON request lines, each with its id; a caller's id echoed; a forged id replaced.
- **Remaining risk:** Logs go to stdout only: shipping them to CloudWatch, with retention, is AWS-008 (Phase 8).

### REL-002 — No global error handling or consistent error format for unexpected errors

- **Pull request(s):** #67
- **What changed:** app/core/errors.py: a pure ASGI middleware just outside the routes logs any unhandled exception once (traceback, route, request id) and answers a JSON 500 in the usual shape, `{"detail": "... quote code <id>", "request_id": "<id>"}`, without the exception's text. It sits inside CORS, so the browser can read the answer (before, a crash looked like a CORS error in the frontend). The middleware order is fixed and documented.
- **Verification:** tests/test_errors.py: a route that raises gives a 500 whose body, X-Request-ID header, CORS header, error log line and request line share one id, and the exception text (with a password in it) is not sent. Integration run: 0 unhandled errors in both servers.
- **Remaining risk:** None found.

### REL-001 — Health check does not check the database or dependencies

- **Pull request(s):** #68
- **What changed:** app/core/health.py: GET /health is liveness only (`{"status": "ok"}`, nothing about the setup). GET /health/ready runs SELECT 1 and compares alembic_version with the code's migration head, on its own NullPool engine with a 3 s connect and 2 s statement timeout; otherwise 503 with which check failed. A release whose migrations haven't run also stays out of rotation.
- **Verification:** tests/test_health.py (DB unreachable → 503 and /health still 200; no alembic table or an old version → 503; at head → 200; a single migration head). Integration run: a server pointed at a stopped database answers /health 200 and /health/ready 503 `{"database": "down"}`; the live server 200.
- **Remaining risk:** The load balancer must be pointed at /health/ready (AWS-004).

### OBS-004 — Personal data in logs

- **Pull request(s):** #69, #75 (retention of stored searches in #70)
- **What changed:** Every email has a template name (booking.<event>, account.verify_email, account.reset_password); outside development the log shows only the template and the recipient's domain, never the address, subject, text or the mail server's error text. Request and error lines show path parameters by name (/api/v1/shared/{token}). JSON lines mask the user part of any email address that slips in (***@gmail.com). uvicorn's access log, which printed raw paths and query strings, is off (#75). Stored hotel-search questions are deleted after NL_QUERY_RETENTION_DAYS (90) by the daily clean-up job (#70).
- **Verification:** tests/test_log_privacy.py (a booking flow logs only templates and domains; an SMTP refusal hides the address; production without SMTP logs nothing of the email; token paths; masking; access log off). Integration run: the share token is in no log line; 0 email addresses in JSON lines and in the worker log; 0 guest names in the demo log.
- **Remaining risk:** Retention of other data (accounts, bookings, files) is PRIV-004 (Phase 6).

### REL-005 — No background job runner

- **Pull request(s):** #70
- **What changed:** Owner decision: a jobs table in Postgres and a worker process. app/core/jobs.py: `jobs` and `job_schedules` (migration 0019); enqueue() joins the caller's transaction; the worker (`python -m scripts.worker`) claims due jobs with FOR UPDATE SKIP LOCKED (any number of workers), retries a failing job after 30 s, 2, 8 and 32 minutes, keeps it as failed after its last attempt, puts back jobs a dead worker left running, and queues periodic jobs once per period (one worker wins the schedule row). Periodic: `bookings.expire` every 15 minutes (BL-002 emails on time with nobody on the site) and `cleanup.daily` (finished jobs after 14 days, stored searches after 90). SIGTERM finishes the job in hand.
- **Verification:** tests/test_jobs.py (runs once, not before it is due, retry pauses then failed, unknown kind, SKIP LOCKED, stale requeue, once per period, the expiry job end to end with its emails, the clean-up, the worker loop starting and stopping). Integration run: the worker started on the live database, ran both periodic jobs and the queued emails, and stopped cleanly on SIGTERM.
- **Remaining risk:** The worker is a second process to run and watch: the admin overview warns when jobs wait 5+ minutes; on AWS it is its own service (AWS-004).

### BE-005 — Emails are sent synchronously inside the request

- **Pull request(s):** #71
- **What changed:** With SMTP_HOST set, send_email() only inserts an `email.send` job; the worker sends it (REL-004). Queueing never breaks the request: if the database itself is down it logs an error and the request still succeeds. Development without SMTP still prints emails to the console.
- **Verification:** tests/test_email_queue.py: with a mail server that takes 3 s, a booking answers in under 2 s with no SMTP connection; the two emails are queued and the worker sends them. Integration run: 0 emails sent inside requests; 4 queued.
- **Remaining risk:** None found.

### REL-004 — Email delivery has no retry and failures are only logged

- **Pull request(s):** #71
- **What changed:** Emails go through the job queue (BE-005): a mail server error makes the job retry (5 attempts over about 45 minutes); after that it is kept as failed. GET /admin/jobs/failed lists them (what, attempts, last error, never the email text) and the admin retries or dismisses each one from a panel on the overview, which also counts them in "Needs your attention". An email's text is wiped from the queue once sent.
- **Verification:** tests/test_email_queue.py (a refusing server: 5 attempts, failed, listed for the admin, retried and sent; dismiss; admins only). Integration run with SMTP pointing at a closed port: 4 emails queued by the requests, retried by the worker (ConnectionRefusedError), then failed and listed; retry 200 → queued; dismiss 204; the overview counted 4 failed.
- **Remaining risk:** Real delivery still needs SMTP/SES settings and domain authentication (AWS-006).

### OBS-002 — No error tracking, metrics or alerting

- **Pull request(s):** #72
- **What changed:** Owner decision: Sentry + CloudWatch. app/core/monitoring.py starts Sentry in the API and the worker only when SENTRY_DSN is set: unexpected errors and ERROR log lines become events tagged with the request id, environment and SENTRY_RELEASE; 10% of requests traced; no user details, cookies, bodies, query strings, local variables or model text, and emails masked. app/core/events.py writes business events as JSON log lines (`booking.<change>`, `payment.succeeded`, `payment.failed`, `payment.refunded_late`, `refund.failed`, `ai.fallback`, `job.failed`). docs/operations/MONITORING.md lists the CloudWatch metric filters and alarms to create (5xx, p95 latency, payment and refund failures, AI fallback share, failed jobs, readiness).
- **Verification:** tests/test_monitoring.py (off without a DSN; with a capturing transport an error arrives with the request id and without the email, token, cookie, query or local variables; a booking, a failed payment and an AI fallback emit their event lines). Integration run: Sentry stays off without a DSN; the demo server wrote booking, payment and audit events.
- **Why still open:** the acceptance criterion is an alarm firing in staging when the 5xx rate rises. That needs AWS (CloudWatch alarms, SNS) and a Sentry DSN from the owner: Phase 8 drill, with AWS-008.

### OBS-003 — AI usage and cost are not recorded

- **Pull request(s):** #73 (with #59, AI-001)
- **What changed:** AI-001 (#59) already counted calls, failures, fallbacks and tokens per Cairo day, feature and model. #73 adds the answer time (ai_usage.answer_ms, migration 0020; average per row) and an estimated cost: LLM_PRICES (`{"model": [input, output]}` US dollars per million tokens) prices each row, today and the period; free-tier models show none. Admin → AI quality → Model usage shows both.
- **Verification:** tests/test_ai_usage.py (average time, cost with and without prices, the JSON setting). Browser: the usage tab with a priced model. Integration run: the usage endpoint answers with no cost when no prices are set.
- **Remaining risk:** Prices are copied by hand from the provider's price list; budget alarms outside the app come with AWS-008.


- **Phase 4 note (2026-12-13):** largely covered by AI-001 (#59): every model call is recorded per Cairo day, feature and model (answered, failed, skipped, tokens) and shown in the admin console with today's count against LLM_DAILY_LIMIT. Still open: cost in money and sending these numbers to the monitoring system (OBS-002).

### SEC-014 — No audit trail for admin and company actions

- **Pull request(s):** #74
- **What changed:** app/core/audit.py: `audit_events` (migration 0021) with actor id and role, action, target, before/after and request id, written in the same transaction as the change and also as a log line. Detailed rows for company approve/reject/suspend, offer flag/unflag and price changes, booking confirm/reject/cancel (company and admin), refund retry, search SQL fixes and background job retry/dismiss; every other successful admin or company write gets a row from a middleware (actor, route, id). A trigger refuses UPDATE and DELETE (only the actor id may become NULL when a user is deleted). GET /admin/audit and Admin → Activity log.
- **Verification:** tests/test_audit.py (approval and suspension, price change, flag and unflag, booking confirm, reject and admin cancel of a paid booking, generic rows, nothing for failed or traveler requests, UPDATE/DELETE refused, the admin list, filters and 403). Integration run: rows for the staff actions on both servers; DELETE refused (append-only).
- **Remaining risk:** Rows are kept forever; include them in the retention policy (PRIV-004).
