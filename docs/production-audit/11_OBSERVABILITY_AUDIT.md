# 11 — Observability Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: logging, metrics, tracing, error tracking, alerting, audit data.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 2 | 2 | 0 | 0 | 4 | 2 | 3 | 1 |

**Category score after Phase 5: 70 / 100** (baseline 18). JSON logs with request ids and one line per request (OBS-001); no personal data in logs (OBS-004); model usage, answer time and estimated cost per day and feature (OBS-003); Sentry ready behind SENTRY_DSN and business events as log lines (OBS-002, app side). Loses points until the CloudWatch metric filters, alarms and notifications exist and fire in staging (OBS-002, AWS-008).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| OBS-001 | Logging is not configured; no structured logs or request ids | High | Yes | Confirmed | Small | Resolved (#66, #75) |
| OBS-002 | No error tracking, metrics or alerting | High | Yes | Confirmed | Medium | Open (app side in #72; staging alarm drill in Phase 8) |
| OBS-003 | AI usage and cost are not recorded | Medium | No | Confirmed | Small | Resolved (#73) |
| OBS-004 | Personal data in logs | Medium | No | Confirmed | Small | Resolved (#69, #75) |

## Findings

### OBS-001 — Logging is not configured; no structured logs or request ids

| Field | Value |
|---|---|
| Issue ID | OBS-001 |
| Category | Observability |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#66, #75) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 5 |

- **Location:** app/ (no logging.basicConfig/dictConfig; `logging.getLogger` used in 12 modules)
- **Current behavior:** Application loggers have no handler; INFO messages (model timings, emails written to log) are dropped and WARNINGs only reach stderr via Python's last-resort handler. No JSON format, no request id.
- **Expected behavior:** JSON logs to stdout with level, logger, request id, user id and route, collected by CloudWatch.
- **Evidence:** grep for basicConfig/dictConfig in app/ returns nothing.
- **Reproduction steps:** Run the API with USE_LLM=true; the 'LLM answered in ms' INFO line never appears.
- **Root cause:** Not configured.
- **Impact:** No production debugging or incident analysis.
- **Recommended fix:** Configure logging at startup (JSON formatter), add request-id middleware, log one line per request.
- **Acceptance criteria:** Every request has a log line with request id; app INFO logs visible.
- **Verification method:** Test that a request produces a structured log line.

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #66, #75
- **What changed:** app/core/logs.py: setup_logging() sends every `egyptora.*` logger to stdout at LOG_LEVEL (INFO), as JSON lines in production (LOG_FORMAT=auto) and readable text in development. A pure ASGI middleware gives each request an id (the caller's X-Request-ID when it is 8–64 safe characters, else a new one), returns it in the X-Request-ID header (exposed through CORS), puts it on every log line written during the request, and writes one `request` line per request: method, route pattern, status, milliseconds (no query string; /health probes skipped). #75 switched off uvicorn's own access log, which the integration run caught printing a share token.
- **Verification:** tests/test_logging.py (header, a caller's id kept and a forged one replaced, the request line, app INFO lines carry the id, JSON and text formats, idempotent setup). Integration run (prod settings, 2 workers): 76 JSON request lines, each with its id; a caller's id echoed; a forged id replaced.
- **Remaining risk:** Logs go to stdout only: shipping them to CloudWatch, with retention, is AWS-008 (Phase 8).


### OBS-002 — No error tracking, metrics or alerting

| Field | Value |
|---|---|
| Issue ID | OBS-002 |
| Category | Observability |
| Severity | High |
| Release blocker | Yes |
| Status | Open (app side in #72; staging alarm drill in Phase 8) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | OBS-001 |
| Remediation phase | 5 |

- **Location:** Repository (no Sentry/OpenTelemetry/CloudWatch metrics)
- **Current behavior:** Errors, latency, booking/payment failures and AI fallbacks are not measured or alerted on.
- **Expected behavior:** Error tracking (e.g. Sentry) and metrics/alarms (CloudWatch) for 5xx rate, latency, payment failures, refund failures, AI fallback rate.
- **Evidence:** No dependency or code for it.
- **Reproduction steps:** N/A
- **Root cause:** Not built.
- **Impact:** Incidents discovered by customers.
- **Recommended fix:** Add Sentry SDK and CloudWatch alarms; emit counters for key business events.
- **Acceptance criteria:** Alarm fires in staging when 5xx rate rises.
- **Verification method:** Staging drill.

#### Phase 5 progress (2026-12-13, main 617befa) — still open

- **Pull request(s):** #72
- **What changed:** Owner decision: Sentry + CloudWatch. app/core/monitoring.py starts Sentry in the API and the worker only when SENTRY_DSN is set: unexpected errors and ERROR log lines become events tagged with the request id, environment and SENTRY_RELEASE; 10% of requests traced; no user details, cookies, bodies, query strings, local variables or model text, and emails masked. app/core/events.py writes business events as JSON log lines (`booking.<change>`, `payment.succeeded`, `payment.failed`, `payment.refunded_late`, `refund.failed`, `ai.fallback`, `job.failed`). docs/operations/MONITORING.md lists the CloudWatch metric filters and alarms to create (5xx, p95 latency, payment and refund failures, AI fallback share, failed jobs, readiness).
- **Verification:** tests/test_monitoring.py (off without a DSN; with a capturing transport an error arrives with the request id and without the email, token, cookie, query or local variables; a booking, a failed payment and an AI fallback emit their event lines). Integration run: Sentry stays off without a DSN; the demo server wrote booking, payment and audit events.
- **Why still open:** the acceptance criterion is an alarm firing in staging when the 5xx rate rises. That needs AWS (CloudWatch alarms, SNS) and a Sentry DSN from the owner: Phase 8 drill, with AWS-008.


### OBS-003 — AI usage and cost are not recorded

| Field | Value |
|---|---|
| Issue ID | OBS-003 |
| Category | Observability |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#73) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | AI-001 |
| Remediation phase | 5 |

- **Location:** app/ai/llm.py (logs only elapsed ms, at INFO, dropped per OBS-001)
- **Current behavior:** Token usage from model responses is ignored; no per-feature/per-user usage.
- **Expected behavior:** Usage per call (feature, model, tokens, latency, fallback) stored or emitted as metrics.
- **Evidence:** complete_json() ignores `usage` in the response.
- **Reproduction steps:** N/A
- **Root cause:** Not built.
- **Impact:** Cannot control AI cost (AI-001).
- **Recommended fix:** Record usage in a table or metrics; dashboard.
- **Acceptance criteria:** Daily usage report per feature.
- **Verification method:** Unit test that usage is recorded.

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #73 (with #59, AI-001)
- **What changed:** AI-001 (#59) already counted calls, failures, fallbacks and tokens per Cairo day, feature and model. #73 adds the answer time (ai_usage.answer_ms, migration 0020; average per row) and an estimated cost: LLM_PRICES (`{"model": [input, output]}` US dollars per million tokens) prices each row, today and the period; free-tier models show none. Admin → AI quality → Model usage shows both.
- **Verification:** tests/test_ai_usage.py (average time, cost with and without prices, the JSON setting). Browser: the usage tab with a priced model. Integration run: the usage endpoint answers with no cost when no prices are set.
- **Remaining risk:** Prices are copied by hand from the provider's price list; budget alarms outside the app come with AWS-008.


- **Phase 4 note (2026-12-13):** largely covered by AI-001 (#59): every model call is recorded per Cairo day, feature and model (answered, failed, skipped, tokens) and shown in the admin console with today's count against LLM_DAILY_LIMIT. Still open: cost in money and sending these numbers to the monitoring system (OBS-002).


### OBS-004 — Personal data in logs

| Field | Value |
|---|---|
| Issue ID | OBS-004 |
| Category | Observability |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#69, #75) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | PRIV-001 |
| Remediation phase | 5 |

- **Location:** app/core/mailer.py:33-34 (full email body logged when SMTP is not set); app/modules/ai_quality/service.py:103-120 (questions stored in nl_queries with user_id)
- **Current behavior:** Without SMTP, emails with guest names, phone-adjacent booking details and stay dates are written to logs; search questions are kept forever with the user id.
- **Expected behavior:** No personal data in logs; retention for stored queries.
- **Evidence:** `log.info("email (not sent, no SMTP_HOST) to=%s subject=%s\n%s", to, subject, body)`.
- **Reproduction steps:** Book without SMTP configured and read the log.
- **Root cause:** Dev convenience.
- **Impact:** Privacy exposure in log storage.
- **Recommended fix:** Log only recipient domain and template id in prod; add retention for nl_queries (DB-005).
- **Acceptance criteria:** No booking content in prod logs.
- **Verification method:** Log assertions in tests.

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #69, #75 (retention of stored searches in #70)
- **What changed:** Every email has a template name (booking.<event>, account.verify_email, account.reset_password); outside development the log shows only the template and the recipient's domain, never the address, subject, text or the mail server's error text. Request and error lines show path parameters by name (/api/v1/shared/{token}). JSON lines mask the user part of any email address that slips in (***@gmail.com). uvicorn's access log, which printed raw paths and query strings, is off (#75). Stored hotel-search questions are deleted after NL_QUERY_RETENTION_DAYS (90) by the daily clean-up job (#70).
- **Verification:** tests/test_log_privacy.py (a booking flow logs only templates and domains; an SMTP refusal hides the address; production without SMTP logs nothing of the email; token paths; masking; access log off). Integration run: the share token is in no log line; 0 email addresses in JSON lines and in the worker log; 0 guest names in the demo log.
- **Remaining risk:** Retention of other data (accounts, bookings, files) is PRIV-004 (Phase 6).

