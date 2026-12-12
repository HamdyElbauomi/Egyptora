# 11 — Observability Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-13 after Phase 4 at main 93856ce · these documents change no application code.

Scope: logging, metrics, tracing, error tracking, alerting, audit data.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 2 | 2 | 0 | 0 | 4 | 2 | 0 | 2 |

**Category score: 18 / 100.** Some loggers exist in 12 modules and AI queries are recorded in nl_queries for review. No logging configuration (OBS-001), no metrics/error tracking/alerts (OBS-002), no AI usage records (OBS-003), personal data in logs (OBS-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| OBS-001 | Logging is not configured; no structured logs or request ids | High | Yes | Confirmed | Small | Open |
| OBS-002 | No error tracking, metrics or alerting | High | Yes | Confirmed | Medium | Open |
| OBS-003 | AI usage and cost are not recorded | Medium | No | Confirmed | Small | Open |
| OBS-004 | Personal data in logs | Medium | No | Confirmed | Small | Open |

## Findings

### OBS-001 — Logging is not configured; no structured logs or request ids

| Field | Value |
|---|---|
| Issue ID | OBS-001 |
| Category | Observability |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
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

### OBS-002 — No error tracking, metrics or alerting

| Field | Value |
|---|---|
| Issue ID | OBS-002 |
| Category | Observability |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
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

### OBS-003 — AI usage and cost are not recorded

| Field | Value |
|---|---|
| Issue ID | OBS-003 |
| Category | Observability |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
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

- **Phase 4 note (2026-12-13):** largely covered by AI-001 (#59): every model call is recorded per Cairo day, feature and model (answered, failed, skipped, tokens) and shown in the admin console with today's count against LLM_DAILY_LIMIT. Still open: cost in money and sending these numbers to the monitoring system (OBS-002).


### OBS-004 — Personal data in logs

| Field | Value |
|---|---|
| Issue ID | OBS-004 |
| Category | Observability |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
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
