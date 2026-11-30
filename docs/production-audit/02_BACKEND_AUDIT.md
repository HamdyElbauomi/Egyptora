# 02 — Backend Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main 02f4f1d · these documents change no application code.

Scope: `app/` (FastAPI 0.165, SQLAlchemy 2.1, Pydantic 2), 113 routes across accounts, catalog, places, trips, chat, sharing, companies, offers, hotels, bookings, payments, landing, admin stats, AI quality and RAG.

What works well (evidence):
- `ruff check` and `ruff format --check` clean; 125 tests pass (`/tmp/audit/pytest.txt` during the audit).
- Ownership checks: bookings and payments look up rows by `user_id` (e.g. `get_own_booking`, `get_own_payment`), other users get 404 (tested in tests/test_bookings.py).
- Roles are re-read from the database on every request (`app/core/deps.py`), so a token's role claim cannot escalate privileges.
- Money is stored in whole EGP integers; booking prices and cancellation policy are snapshotted on the booking.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 4 | 3 | 0 | 10 | 4 | 1 | 3 |

**Category score after Phase 1: 70 / 100** (baseline 66). Over-long input is a 422 everywhere, enforced by a schema-wide test (BE-001). Blocking calls, races and idempotency remain.

Baseline evidence: 125 passing tests, Pydantic validation on most inputs, ownership checks on bookings/payments, role taken from the DB not the token. Loses points for 500s on over-long input (BE-001), blocking calls in async handlers (BE-002), unprotected state transitions (BE-003) and no idempotency (BE-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| BE-001 | Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 | High | Yes | Confirmed | Small | Resolved (#34) |
| BE-002 | Blocking calls inside async endpoints stall the whole worker | High | Yes | Confirmed | Small | Open |
| BE-003 | Booking status changes are not protected against concurrent updates | Medium | No | Potential risk | Medium | Open |
| BE-004 | No idempotency for booking creation and payment start | Medium | No | Confirmed | Small | Open |
| BE-005 | Emails are sent synchronously inside the request | Medium | No | Confirmed | Medium | Open |
| BE-006 | Registration race returns 500 instead of 409 | Low | No | Potential risk | Small | Open |
| BE-007 | Uploaded file written before the database commit (orphans) | Low | No | Confirmed | Small | Open |
| BE-008 | Paymob callback does not verify amount and currency | Medium | Yes | Confirmed | Small | Open |
| BE-009 | Paymob integration not verified against Paymob (only a mocked API) | High | Yes | Could not verify | Medium | Open |
| BE-010 | Refund failure leaves a paid booking for a closed request without alert | Low | No | Confirmed | Small | Open |

## Findings

### BE-001 — Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500

| Field | Value |
|---|---|
| Issue ID | BE-001 |
| Category | Backend |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#34) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 1 |

- **Location:** app/modules/accounts/schemas.py:9-10, :41-43 (`password` no max, `language` no max vs String(8)); app/core/security.py:14-15; app/modules/companies/router_portal.py:34, :37
- **Current behavior:** A password over 72 bytes makes bcrypt raise ValueError → 500 on register, login and password change; a `language` over 8 characters → 500 (DataError).
- **Expected behavior:** 422 with a clear message for over-long input.
- **Evidence:** Audit run: register with an 80-char password → 500 (`ValueError: password cannot be longer than 72 bytes`), login with an 80-char password → 500, register with language='english-language' → 500 (`StringDataRightTruncation`).
- **Reproduction steps:** See evidence (local API).
- **Root cause:** Field limits missing in schemas; bcrypt 5 raises instead of truncating.
- **Impact:** Unhandled 500s, noisy errors, and an easy way to trigger expensive error paths.
- **Recommended fix:** Add `max_length=72` (bytes) to passwords or pre-hash; restrict language to an enum; add max_length to every free-text field mapped to VARCHAR.
- **Acceptance criteria:** All listed inputs return 422; no 500 in the API log.
- **Verification method:** Parametrised API tests for each field.

#### Resolution (Phase 1, verified 2026-11-30 on main 02f4f1d)

- **Pull request(s):** #34
- **What changed:** New `app/core/limits.py` (passwords at most 72 bytes, Language `en|ar`, Url/ShortText/Text/LongText) used by every request schema and the company sign-up form; list sizes limited; `verify_password` treats over-long input as a miss.
- **Verification:** tests/test_input_limits.py, including a schema-wide test that fails CI when a request field has no limit; integration run with live settings: 80-character password on register and login, bad language and 41-character phone all 422, no file left on disk, 0 responses with status 500 in the API log.
- **Remaining risk:** Query parameters (search boxes) have no length limit; they only filter, no 500 seen. The hotels CSV import bypasses the schemas (TEXT columns, no 500). Website URL validation is still SEC-015. The frontend has no maxLength on inputs; the API's 422 message is shown instead.

### BE-002 — Blocking calls inside async endpoints stall the whole worker

| Field | Value |
|---|---|
| Issue ID | BE-002 |
| Category | Backend |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | PERF-002 |
| Remediation phase | 4 |

- **Location:** app/modules/places/router.py:26-42 (`async def scan` → `recognize()` → sync httpx up to 25 s); app/modules/companies/router_portal.py:30 (`async def register_company` → bcrypt); app/modules/payments/router.py:71 (`async def paymob_webhook` with sync DB I/O); app/ai/recognizer.py:141-143 (`recognize_route`)
- **Current behavior:** These handlers run on the event loop and call blocking code (HTTP to the model, bcrypt, SQLAlchemy). While one scan waits for the vision model, every other request on that worker waits too.
- **Expected behavior:** Blocking work runs in the threadpool (plain `def` handlers or `run_in_threadpool`) or uses async clients.
- **Evidence:** `async def scan(...)` → `result = recognize(content, known_monuments(db))` → `httpx.post(..., timeout=25)`.
- **Reproduction steps:** With USE_LLM=true, start one scan and in parallel call GET /health: /health waits until the scan finishes.
- **Root cause:** Async handlers used for `await file.read()` while the rest stayed synchronous.
- **Impact:** One slow model call freezes a worker for up to 25 s; under load the API appears down.
- **Recommended fix:** Read the upload with `await`, then `await run_in_threadpool(recognize, ...)`; same for bcrypt and DB work, or make these handlers sync and read files with `file.file.read()`.
- **Acceptance criteria:** Concurrent /health latency stays low during a slow scan.
- **Verification method:** Load test with a mocked slow model.

### BE-003 — Booking status changes are not protected against concurrent updates

| Field | Value |
|---|---|
| Issue ID | BE-003 |
| Category | Backend |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Potential risk |
| Effort | Medium |
| Dependencies | None |
| Remediation phase | 3 |

- **Location:** app/modules/bookings/service.py:106-141 (confirm/reject/cancel), app/modules/payments/service.py:54-81 (`settle`)
- **Current behavior:** Status checks and updates are read-then-write without row locks or a version column. Two requests (e.g. traveler cancel and payment callback, or company reject and payment) can both pass their checks; the last commit wins.
- **Expected behavior:** Transitions are atomic: `SELECT ... FOR UPDATE` on the booking/payment row, or conditional UPDATE ... WHERE status = expected.
- **Evidence:** No `with_for_update()` in bookings/ or payments/.
- **Reproduction steps:** Not reproduced (needs precise timing); code path analysis only.
- **Root cause:** Simple ORM updates.
- **Impact:** A cancelled booking can end up `paid` with no refund, or a paid booking can be rejected.
- **Recommended fix:** Lock the row in each transition and re-check status after locking; make settle() idempotent per provider transaction id.
- **Acceptance criteria:** Concurrent transition tests always end in a valid state.
- **Verification method:** Concurrency test with two threads per pair of transitions.

### BE-004 — No idempotency for booking creation and payment start

| Field | Value |
|---|---|
| Issue ID | BE-004 |
| Category | Backend |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 3 |

- **Location:** app/modules/bookings/router.py (`POST /bookings`); app/modules/payments/router.py:42-50 (`POST /bookings/{id}/pay`)
- **Current behavior:** Repeating a request (double click, retry after a network error) creates another booking or another pending payment.
- **Expected behavior:** An Idempotency-Key header (or natural key) returns the original result for repeats.
- **Evidence:** No duplicate check in create_booking(); start_payment() always inserts a Payment.
- **Reproduction steps:** POST the same booking body twice → two bookings.
- **Root cause:** Not designed.
- **Impact:** Duplicate requests to companies; several open payment sessions for one booking.
- **Recommended fix:** Accept an Idempotency-Key; reuse an existing pending payment for the same booking.
- **Acceptance criteria:** Repeated requests with the same key return the same resource.
- **Verification method:** API tests for repeats.

### BE-005 — Emails are sent synchronously inside the request

| Field | Value |
|---|---|
| Issue ID | BE-005 |
| Category | Backend |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | REL-004 |
| Remediation phase | 5 |

- **Location:** app/core/mailer.py:28-45; app/modules/bookings/service.py:204-230 (`notify`), called from routers after commit
- **Current behavior:** With SMTP configured, each booking action opens an SMTP connection (10 s timeout) up to twice before responding.
- **Expected behavior:** Emails are queued and sent by a worker with retries.
- **Evidence:** `with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10)` inside the request path.
- **Reproduction steps:** Point SMTP_HOST at an unreachable host and confirm a booking: the response takes ~10–20 s.
- **Root cause:** No background job system.
- **Impact:** Slow responses; lost emails on transient failures (only logged).
- **Recommended fix:** Use an outbox table + worker, or SQS + Lambda/SES (see AWS-006).
- **Acceptance criteria:** Booking endpoints respond without waiting for SMTP; failed emails are retried.
- **Verification method:** Tests with a failing mail transport.

### BE-006 — Registration race returns 500 instead of 409

| Field | Value |
|---|---|
| Issue ID | BE-006 |
| Category | Backend |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Potential risk |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** app/modules/accounts/router.py:45-56; app/modules/companies/router_portal.py:49-56
- **Current behavior:** Check-then-insert on email; two simultaneous registrations hit the unique constraint and raise IntegrityError → 500.
- **Expected behavior:** 409 in both cases.
- **Evidence:** No IntegrityError handling.
- **Reproduction steps:** Send two identical registrations concurrently.
- **Root cause:** Missing exception mapping.
- **Impact:** Rare 500s.
- **Recommended fix:** Catch IntegrityError and return 409.
- **Acceptance criteria:** Concurrent duplicates return 201 + 409.
- **Verification method:** Concurrency test.

### BE-007 — Uploaded file written before the database commit (orphans)

| Field | Value |
|---|---|
| Issue ID | BE-007 |
| Category | Backend |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | AWS-001 |
| Remediation phase | 9 |

- **Location:** app/modules/companies/router_portal.py:54-70; app/core/storage.py:41-44
- **Current behavior:** The license is saved to disk, then the company row is committed; if the commit fails the file stays without a record.
- **Expected behavior:** Write after validation and clean up on failure (or upload to a staging prefix with lifecycle rules).
- **Evidence:** Order of calls in register_company. Audit probe: the 41-character-phone registration (SEC-015) returned 500 and left the uploaded licence under uploads/companies/<id>/ for a user id that does not exist after rollback (probe file removed afterwards).
- **Reproduction steps:** Register a company with a 41-character phone; the licence file stays on disk although no user or company row exists.
- **Root cause:** No compensation step.
- **Impact:** Storage leaks over time.
- **Recommended fix:** Delete the file in an exception handler; with S3 use a lifecycle rule for orphan prefixes.
- **Acceptance criteria:** No orphan files after failed registrations.
- **Verification method:** Unit test with a forced commit error.

- **Phase 1 re-audit note:** The SEC-015 probe no longer reaches the file save (422 earlier, #34), but any other failure after the save still leaves an orphan file.

### BE-008 — Paymob callback does not verify amount and currency

| Field | Value |
|---|---|
| Issue ID | BE-008 |
| Category | Backend |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | BE-009 |
| Remediation phase | 3 |

- **Location:** app/modules/payments/router.py:71-100
- **Current behavior:** Success is accepted from `obj.success` with a valid HMAC; `amount_cents` and `currency` are not compared with the Payment.
- **Expected behavior:** Reject (and alert on) callbacks whose amount or currency differ from the payment.
- **Evidence:** No reference to amount_cents in router.py.
- **Reproduction steps:** Code review.
- **Root cause:** Minimal integration.
- **Impact:** Partial or mismatched payments could mark a booking paid.
- **Recommended fix:** Compare amount_cents == payment.amount*100 and currency == payment.currency before settling.
- **Acceptance criteria:** Mismatched callbacks leave the payment pending and are logged.
- **Verification method:** Unit tests with mismatched amounts.

### BE-009 — Paymob integration not verified against Paymob (only a mocked API)

| Field | Value |
|---|---|
| Issue ID | BE-009 |
| Category | Backend |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Could not verify |
| Effort | Medium |
| Dependencies | SEC-001 |
| Remediation phase | 3 |

- **Location:** app/modules/payments/providers.py:58-150 (Intention API body, unified checkout URL, HMAC field list, refund endpoint)
- **Current behavior:** The adapter follows Paymob's public documentation from memory; it has only been tested against a mocked HTTP layer.
- **Expected behavior:** End-to-end test with Paymob sandbox keys: payment, failed payment, callback HMAC, refund.
- **Evidence:** tests/test_bookings.py mocks httpx.post; no sandbox credentials available during the audit.
- **Reproduction steps:** Run the flow with Paymob test keys in staging.
- **Root cause:** No sandbox account during development.
- **Impact:** Payments may fail or callbacks may be rejected in production.
- **Recommended fix:** Get sandbox keys, run the flow, fix field names; add a contract test with recorded sandbox payloads.
- **Acceptance criteria:** Sandbox payment, decline and refund work; recorded callback verifies.
- **Verification method:** Staging e2e test.

### BE-010 — Refund failure leaves a paid booking for a closed request without alert

| Field | Value |
|---|---|
| Issue ID | BE-010 |
| Category | Backend |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | OBS-002 |
| Remediation phase | 3 |

- **Location:** app/modules/payments/service.py:71-78 (`settle`)
- **Current behavior:** When money arrives for a closed booking and the refund fails, only `failure_reason` is set; nobody is notified.
- **Expected behavior:** Alert an admin and show it in the admin console.
- **Evidence:** `payment.failure_reason = "Paid after the booking closed; refund failed, refund it by hand"`.
- **Reproduction steps:** Simulate a refund error in a test.
- **Root cause:** No alerting path.
- **Impact:** Customer charged without service.
- **Recommended fix:** Create an admin task/alert and log at ERROR (OBS-002).
- **Acceptance criteria:** Failed refunds appear in the admin overview.
- **Verification method:** Unit test.
