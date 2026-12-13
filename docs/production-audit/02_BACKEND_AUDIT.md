# 02 — Backend Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-13 after Phase 5 at main 617befa · these documents change no application code.

Scope: `app/` (FastAPI 0.165, SQLAlchemy 2.1, Pydantic 2), 113 routes across accounts, catalog, places, trips, chat, sharing, companies, offers, hotels, bookings, payments, landing, admin stats, AI quality and RAG.

What works well (evidence):
- `ruff check` and `ruff format --check` clean; 125 tests pass (`/tmp/audit/pytest.txt` during the audit).
- Ownership checks: bookings and payments look up rows by `user_id` (e.g. `get_own_booking`, `get_own_payment`), other users get 404 (tested in tests/test_bookings.py).
- Roles are re-read from the database on every request (`app/core/deps.py`), so a token's role claim cannot escalate privileges.
- Money is stored in whole EGP integers; booking prices and cancellation policy are snapshotted on the booking.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 4 | 3 | 0 | 10 | 4 | 8 | 0 |

**Category score after Phase 5: 84 / 100** (baseline 66). Over-long input is a 422 (BE-001); blocking work runs in threads (BE-002); booking transitions lock their rows and repeated requests return the first result (BE-003, BE-004); Paymob callbacks check amount and currency (BE-008, BE-009); failed refunds reach the admin (BE-010); emails are queued, never sent inside a request (BE-005). Every Backend blocker is resolved; the remaining Medium/Low items are open.

Baseline evidence: 125 passing tests, Pydantic validation on most inputs, ownership checks on bookings/payments, role taken from the DB not the token. Loses points for 500s on over-long input (BE-001), blocking calls in async handlers (BE-002), unprotected state transitions (BE-003) and no idempotency (BE-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| BE-001 | Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 | High | Yes | Confirmed | Small | Resolved (#34) |
| BE-002 | Blocking calls inside async endpoints stall the whole worker | High | Yes | Confirmed | Small | Resolved (#58) |
| BE-003 | Booking status changes are not protected against concurrent updates | Medium | No | Potential risk | Medium | Resolved (#48) |
| BE-004 | No idempotency for booking creation and payment start | Medium | No | Confirmed | Small | Resolved (#49) |
| BE-005 | Emails are sent synchronously inside the request | Medium | No | Confirmed | Medium | Resolved (#71) |
| BE-006 | Registration race returns 500 instead of 409 | Low | No | Potential risk | Small | Open |
| BE-007 | Uploaded file written before the database commit (orphans) | Low | No | Confirmed | Small | Open |
| BE-008 | Paymob callback does not verify amount and currency | Medium | Yes | Confirmed | Small | Resolved (#47) |
| BE-009 | Paymob integration not verified against Paymob (only a mocked API) | High | Yes | Could not verify | Medium | Resolved (#47) |
| BE-010 | Refund failure leaves a paid booking for a closed request without alert | Low | No | Confirmed | Small | Resolved (#52) |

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
| Status | Resolved (#58) |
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

#### Resolution (Phase 4, verified 2026-12-13 on main 93856ce)

- **Pull request(s):** #58
- **What changed:** Scan, company sign-up and licence upload, place images, offer and hotel CSV imports and the AI recognize route are plain def (file saving is sync), so they run in worker threads. The Paymob webhook stays async only to read its body and hands the work to run_in_threadpool. A test fails if any other async route appears.
- **Verification:** tests/test_no_blocking_async.py. Load run (1 worker, vision model that takes 8 s, 5 scans at once): GET /health max 32 s → 7 ms.
- **Remaining risk:** None found.


### BE-003 — Booking status changes are not protected against concurrent updates

| Field | Value |
|---|---|
| Issue ID | BE-003 |
| Category | Backend |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#48) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #48
- **What changed:** Status changes lock the booking row (SELECT … FOR UPDATE, read again under the lock): confirm, reject, traveler cancel, company/admin cancel, starting a payment, and settle(), which locks the booking, then the payment, and re-reads both. Every path takes the locks in the same order (booking, then payment).
- **Verification:** tests/test_booking_races.py: two real database sessions, one holding the lock: a payment arriving during a cancel waits and is refunded; a reject during payment waits and gets 409; a repeated callback is ignored; with the locks removed these three tests fail. Plus 9 confirm/reject/cancel requests at once over the API (never a 500, final status consistent). Integration run with 2 workers: Pay pressed 5 times at once → one payment row.
- **Remaining risk:** None found.


### BE-004 — No idempotency for booking creation and payment start

| Field | Value |
|---|---|
| Issue ID | BE-004 |
| Category | Backend |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#49) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #49
- **What changed:** Natural keys instead of an Idempotency-Key header: the same booking request (offer, check-in, nights, rooms) while the traveler's request is open returns that booking with 200, under a lock on the traveler's row so copies sent together make one booking; Pay within 30 minutes of a pending attempt returns it with 200 and the same checkout link (one call to Paymob). Declined or older attempts are not reused.
- **Verification:** tests/test_idempotency.py (twice, 5 copies at once, other dates/rooms/after cancel, Pay twice, Pay ×3 with Paymob = one Intention call, declined or old attempt). Integration run with 2 workers: 201 then 200 with the same id; 5 copies at once → one 201, four 200s, one booking.
- **Remaining risk:** A traveler who really wants two identical rooms requests rooms=2 instead (by design).


### BE-005 — Emails are sent synchronously inside the request

| Field | Value |
|---|---|
| Issue ID | BE-005 |
| Category | Backend |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#71) |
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

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #71
- **What changed:** With SMTP_HOST set, send_email() only inserts an `email.send` job; the worker sends it (REL-004). Queueing never breaks the request: if the database itself is down it logs an error and the request still succeeds. Development without SMTP still prints emails to the console.
- **Verification:** tests/test_email_queue.py: with a mail server that takes 3 s, a booking answers in under 2 s with no SMTP connection; the two emails are queued and the worker sends them. Integration run: 0 emails sent inside requests; 4 queued.
- **Remaining risk:** None found.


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
| Status | Resolved (#47) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #47
- **What changed:** The webhook compares amount_cents with the payment's amount × 100 and the currency with the payment's before settling. A correctly signed callback with another amount or currency (or a non-numeric amount) changes nothing and logs a warning with the payment id and the two amounts, no personal data; Paymob still gets 200.
- **Verification:** tests/test_paymob_contract.py: 10 EGP, 1 piastre more, USD and "abc" all leave the payment pending and the booking confirmed, the warning is logged without personal data, and the right callback afterwards still pays.
- **Remaining risk:** None found.


### BE-009 — Paymob integration not verified against Paymob (only a mocked API)

| Field | Value |
|---|---|
| Issue ID | BE-009 |
| Category | Backend |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#47) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #47
- **What changed:** Owner decision (2026-12-12): the launch takes no real payments; live payments stay switchable. So the adapter was checked against Paymob's published documentation instead of a sandbox run: the HMAC message matches Paymob's own sample string exactly, and the Intention body (amount in cents, integer integration ids, items adding up, special_reference returned as merchant_order_id, callback URLs, Token secret key) and the refund request follow the docs. Two differences were found and fixed: the refund sends transaction_id as an integer, and "true"/"false" sent as text are read correctly (a text "false" counted as true before). The provider docstring and the README say what was and wasn't checked.
- **Verification:** tests/test_paymob_contract.py (HMAC sample string, Egypt sample, booleans, Intention body, declined callback) and tests/test_bookings.py (refund request and auth header).
- **Remaining risk:** Acceptance deviation by owner decision: no sandbox payment, decline or refund was run. Run them with Paymob test keys before switching real payments on (README, release checklist).


### BE-010 — Refund failure leaves a paid booking for a closed request without alert

| Field | Value |
|---|---|
| Issue ID | BE-010 |
| Category | Backend |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#52) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #52
- **What changed:** When money arrives for a closed booking and the automatic refund fails, the payment is marked refund_due (migration 0013) and an ERROR is logged with ids only. The admin overview counts them, the admin bookings page lists them with a Retry refund button (POST /admin/payments/{id}/refund; 502 and still listed if the provider refuses again).
- **Verification:** tests/test_refunds_due.py (listed and logged without personal data, retry until it works then 409, roles, a working refund lists nothing). Integration run: list empty and overview count 0 after the normal flows.
- **Remaining risk:** Alerting outside the app (email, pager) comes with OBS-002. *Phase 5: a failed refund now writes a `refund.failed` event and an ERROR line (Sentry when configured); the CloudWatch alarm is set up in Phase 8 (#72).*
