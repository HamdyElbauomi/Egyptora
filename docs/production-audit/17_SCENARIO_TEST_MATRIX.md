# 17 — Scenario Test Matrix

> Egyptora production readiness audit · 2026-11-29 · commit a3ab873 (main) · audit only: no application code was changed.

"Observed" says how it was checked: a live local probe, the automated tests, a browser walk-through on the local stack, or code review. Nothing was run against production or any external payment, email or AI service.

Totals: 63 scenarios — Pass 17, Fail 38, Not Tested 4, Blocked 4.

| Scenario ID | Feature | Scenario | Expected | Observed | Result | Related Issue IDs |
|---|---|---|---|---|---|---|
| SC-001 | Auth | Register a traveler with valid data | 201 with tokens | 201 with tokens (tests/test_p1_accounts.py) | Pass | — |
| SC-002 | Auth | Register with an 80-character password | 422 validation error | 500 Internal Server Error (bcrypt ValueError) | Fail | BE-001 |
| SC-003 | Auth | Register with language longer than 8 characters | 422 | 500 (StringDataRightTruncation) | Fail | BE-001 |
| SC-004 | Auth | Log in with an 80-character password | 401 | 500 | Fail | BE-001 |
| SC-005 | Auth | 10 wrong passwords in a row for one account | Throttled or locked after a few attempts | All 10 returned 401 immediately | Fail | SEC-005 |
| SC-006 | Auth | Register with an existing email | Generic response or rate-limited | 409 'Email already registered' | Fail | SEC-012 |
| SC-007 | Auth | Use refresh token after logout | 401 | Code review: logout is a no-op, refresh still works | Fail | SEC-007 |
| SC-008 | Auth | Forgot password | Reset email flow | No endpoint | Fail | SEC-013 |
| SC-009 | Auth | Token with role claim changed | Role ignored | Role re-read from DB (app/core/deps.py) | Pass | — |
| SC-010 | Config | Start without JWT_SECRET | Startup refused in prod | Starts with the repository default secret | Fail | SEC-002 |
| SC-011 | AI routes | POST /api/v1/ai/nl2sql without a token | 401/404 in prod | 200 | Fail | SEC-003 |
| SC-012 | AI routes | POST /api/v1/ai/chat without a token | 401/404 in prod | 200 | Fail | SEC-003 |
| SC-013 | Hotel search | SQL with comma join to users passes the guard | Rejected | check_sql accepted it; run_readonly returned rows (local DB) | Fail | SEC-004 |
| SC-014 | Hotel search | SQL with quoted "users" table | Rejected | Accepted | Fail | SEC-004 |
| SC-015 | Hotel search | DROP/UPDATE statement from the model | Rejected | Rejected by keyword check (tests) | Pass | — |
| SC-016 | Uploads | Open a company licence URL without a token | 401/403 | File served | Fail | SEC-006 |
| SC-017 | Uploads | Upload a non-image with Content-Type image/jpeg | Rejected | Code review: stored as .jpg | Fail | SEC-011 |
| SC-018 | Uploads | Upload an image larger than 5 MB | 400 | 400 (tests) | Pass | — |
| SC-019 | Headers | Security headers on API responses | HSTS, nosniff, frame protection | None present | Fail | SEC-009 |
| SC-020 | Docs | GET /docs in production configuration | Disabled or protected | 200 (no setting to turn it off) | Fail | SEC-002 |
| SC-021 | Trips | Plan a trip from interests, cities and dates | Itinerary created | Created (browser walk-through, tests) | Pass | — |
| SC-022 | Trips | Change travelers from 1 to 2 | Per-person cost changes | Cost unchanged | Fail | BL-004 |
| SC-023 | Trips | Another user's trip by id | 404 | 404 (tests) | Pass | — |
| SC-024 | Chat | Ask the chat to change the trip | Proposal shown; Keep applies it | Works with rules engine (tests, browser) | Pass | — |
| SC-025 | Chat | Chat while the model provider is down | Fast fallback | Code review: waits up to 25 s per call, then falls back | Fail | AI-002 |
| SC-026 | Scan | Scan a monument photo (mock) | Recognised with place info | Recognised (tests, browser) | Pass | — |
| SC-027 | Scan | Slow vision model during a scan | Other requests unaffected | Code review: event loop blocked for the call | Fail | BE-002 |
| SC-028 | Sharing | Open a shared trip link anonymously | Read-only trip | Works (tests, browser) | Pass | — |
| SC-029 | Booking | Book an offer, company confirms, traveler pays (fake) | Paid booking | Paid (browser walk-through, tests) | Pass | SEC-001 |
| SC-030 | Payments | Call fake-complete in production configuration | 404 | Available whenever Paymob is not fully configured | Fail | SEC-001 |
| SC-031 | Payments | Paymob sandbox payment end to end | Paid booking | No sandbox keys | Blocked | BE-009 |
| SC-032 | Payments | Paymob callback with a different amount | Rejected | Code review: amount not checked | Fail | BE-008 |
| SC-033 | Payments | Paymob callback with bad HMAC | 403 | 403 (tests) | Pass | — |
| SC-034 | Payments | Pay after the check-in date passed | 409 | Code review: allowed | Fail | BL-002 |
| SC-035 | Payments | Payment arrives after the traveler cancelled | Refund | Refunded (tests) | Pass | — |
| SC-036 | Booking | Double-click Book | One booking | Two bookings | Fail | BE-004 |
| SC-037 | Booking | Cancel and payment callback at the same time | Consistent final state | Not reproduced; no row locks | Not Tested | BE-003 |
| SC-038 | Booking | Pending request older than a week | Expired | Stays pending | Fail | BL-002 |
| SC-039 | Booking | Company cancels a paid booking | Refund flow | Not possible | Fail | BL-003 |
| SC-040 | Booking | Another traveler's booking by id | 404 | 404 (tests) | Pass | — |
| SC-041 | Reviews | Review a company without a booking | 403 | Allowed after choosing its offer in a trip | Fail | BL-001 |
| SC-042 | Reviews | Second review by creating a new trip | Rejected | Allowed | Fail | BL-001 |
| SC-043 | Company | Register with a 41-character phone | 422 | 500, and the uploaded licence file stayed on disk | Fail | SEC-015, BE-007 |
| SC-044 | Company | Pending company cannot publish offers | 403 | 403 (tests) | Pass | — |
| SC-045 | Admin | Non-admin calls /admin/stats | 403 | 403 (tests) | Pass | — |
| SC-046 | Admin | Approve/suspend company leaves audit record | Audit row | Only approved_by/at | Fail | SEC-014 |
| SC-047 | Health | GET /health with the database stopped | 503 on readiness | Code review: 200 always | Fail | REL-001 |
| SC-048 | Logging | App INFO logs appear in output | Structured log lines | No logging configured | Fail | OBS-001 |
| SC-049 | Tests | Run pytest with DATABASE_URL pointing at a real DB | Refuses | Code review: drops all tables (NOT executed) | Fail | DB-001 |
| SC-050 | Privacy | Delete my account | Account and data removed | No endpoint | Fail | PRIV-002 |
| SC-051 | Privacy | Find privacy policy and terms | Linked pages | Not present | Fail | PRIV-001 |
| SC-052 | Frontend | Colour contrast (axe WCAG AA) on landing, sign-in, plan, trip, hotels, bookings | 0 violations | 34 contrast violations in total | Fail | FE-001 |
| SC-053 | Frontend | Phone width 390 px on traveler screens | No horizontal scroll | No overflow found on screens visited | Pass | — |
| SC-054 | Frontend | Sign out in one tab, act in another | Other tab signed out | Code review: stays signed in until reload | Fail | FE-004 |
| SC-055 | Frontend | Arabic / RTL interface | Available | English only | Fail | FE-002 |
| SC-056 | Load | 10 concurrent users (cheap reads) | p95 < 500 ms | Measured at 20 concurrency: /hotels p95 156 ms, /landing p95 367 ms (local) | Pass | PERF-001 |
| SC-057 | Load | 100 concurrent users | p95 < 500 ms | Not measured (estimate only in 07) | Not Tested | PERF-005, QA-004 |
| SC-058 | Load | 1,000 concurrent users | p95 < 800 ms, < 1% errors | Not measured; needs AWS staging | Not Tested | PERF-005, AWS-001 |
| SC-059 | Load | 10,000 concurrent users | Autoscaling holds SLO | Not measured; architecture changes needed first | Not Tested | PERF-005 |
| SC-060 | Load | Burst of 10 concurrent logins | p95 < 1 s | p95 1.7 s on one worker (local) | Fail | PERF-001 |
| SC-061 | AI | Real model quality (search, chat, Q&A, scan) | Meets target accuracy | No model key during the audit | Blocked | AI-004 |
| SC-062 | Email | Booking emails through real SMTP/SES | Delivered | No SMTP configured; emails only logged | Blocked | AWS-006, REL-004 |
| SC-063 | Backup | Restore the database from backup | Restored within RTO | No backup setup | Blocked | DB-005 |
