# 17 — Scenario Test Matrix

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

"Observed" says how it was checked: a live local probe, the automated tests, a browser walk-through on the local stack, or code review. Nothing was run against production or any external payment, email or AI service.

Phase 6 re-audit (2026-12-14, main 41706e1): 3 scenarios re-tested (SC-017, SC-050, SC-051), all now pass.

Phase 5 re-audit (2026-12-13, main 617befa): 4 scenarios re-tested (SC-046, SC-047, SC-048, SC-062); the first three now pass, SC-062 stays blocked until real email (SES) is set up.

Phase 4 re-audit (2026-12-13, main 93856ce): 4 scenarios re-tested (SC-025, SC-027, SC-056, SC-060); SC-025 and SC-027 now pass, SC-060 still fails locally (sign-in is slow by design; re-test on staging).

Phase 3 re-audit (2026-12-12, main 602bfde): 8 scenarios re-tested (SC-022, SC-031, SC-032, SC-034, SC-036 to SC-039); 7 now pass, SC-031 stays blocked by the owner decision on payments.

Phase 2 re-audit (2026-12-12, main 262f7fa): 11 scenarios re-tested (SC-005 to SC-008, SC-013, SC-014, SC-016, SC-020, SC-041, SC-042, SC-054), all now pass.

Phase 1 re-audit (2026-11-30, main 02f4f1d): 12 scenarios re-tested (their Observed column says so) and 8 added (SC-064 to SC-071).

Totals: 71 scenarios — Pass 60, Fail 4, Not Tested 3, Blocked 4.

| Scenario ID | Feature | Scenario | Expected | Observed | Result | Related Issue IDs |
|---|---|---|---|---|---|---|
| SC-001 | Auth | Register a traveler with valid data | 201 with tokens | 201 with tokens (tests/test_p1_accounts.py) | Pass | — |
| SC-002 | Auth | Register with an 80-character password | 422 validation error | 422 naming password (re-test after #34) | Pass | BE-001 |
| SC-003 | Auth | Register with language longer than 8 characters | 422 | 422 naming language (re-test after #34) | Pass | BE-001 |
| SC-004 | Auth | Log in with an 80-character password | 401 or 422, never 500 | 422 (re-test after #34) | Pass | BE-001 |
| SC-005 | Auth | 10 wrong passwords in a row for one account | Throttled or locked after a few attempts | Locked: after 10 wrong passwords for one account, 429 with Retry-After for 15 minutes; 20 sign-ins per minute per IP (tests, Phase 2 integration run) | Pass | SEC-005 |
| SC-006 | Auth | Register with an existing email | Generic response or rate-limited | 409 kept on purpose (the form needs it); rate-limited to 10 sign-ups per hour per IP (#39, #45) | Pass | SEC-012 |
| SC-007 | Auth | Use refresh token after logout | 401 | Refresh 401 and access token 401 right after logout, on 4 tries across 2 workers (#42, integration run) | Pass | SEC-007 |
| SC-008 | Auth | Forgot password | Reset email flow | Reset link by email, 30 minutes, single use; same answer for every email (#41) | Pass | SEC-013 |
| SC-009 | Auth | Token with role claim changed | Role ignored | Role re-read from DB (app/core/deps.py) | Pass | — |
| SC-010 | Config | Start without JWT_SECRET | Startup refused in prod | Startup refused, every problem listed, no values echoed (#29, integration run) | Pass | SEC-002 |
| SC-011 | AI routes | POST /api/v1/ai/nl2sql without a token | 401/404 in prod | 404 with production settings; 401 without login / 403 for non-admins when mounted elsewhere (#33) | Pass | SEC-003 |
| SC-012 | AI routes | POST /api/v1/ai/chat without a token | 401/404 in prod | 404 with production settings; admin-only when mounted (#33) | Pass | SEC-003 |
| SC-013 | Hotel search | SQL with comma join to users passes the guard | Rejected | Refused by the parse-tree check; the read-only user gets permission denied for users (#37) | Pass | SEC-004 |
| SC-014 | Hotel search | SQL with quoted "users" table | Rejected | Refused, also with U& escaped names (#37) | Pass | SEC-004 |
| SC-015 | Hotel search | DROP/UPDATE statement from the model | Rejected | Rejected by keyword check (tests) | Pass | — |
| SC-016 | Uploads | Open a company licence URL without a token | 401/403 | Stored path 404; only a signed, expiring link opens it; tampered link 403 (#38) | Pass | SEC-006 |
| SC-017 | Uploads | Upload a non-image with Content-Type image/jpeg | Rejected | 400 (re-test after #81; tests/test_upload_checks.py, integration run) | Pass | SEC-011 |
| SC-018 | Uploads | Upload an image larger than 5 MB | 400 | 400 (tests) | Pass | — |
| SC-019 | Headers | Security headers on API responses | HSTS, nosniff, frame protection | None present | Fail | SEC-009 |
| SC-020 | Docs | GET /docs in production configuration | Disabled or protected | 404 for /docs, /redoc and /openapi.json with complete live production settings (#43) | Pass | SEC-017 |
| SC-021 | Trips | Plan a trip from interests, cities and dates | Itinerary created | 201 with production AI settings (AI_MOCK=false, no model), live and demo (after #36; was 500 at the re-audit) | Pass | AI-008 |
| SC-022 | Trips | Change travelers from 1 to 2 | Per-person cost changes | Per person falls when the room is shared; group cost and rooms shown (#53, integration run: 4800 → 2400 each) | Pass | BL-004 |
| SC-023 | Trips | Another user's trip by id | 404 | 404 (tests) | Pass | — |
| SC-024 | Chat | Ask the chat to change the trip | Proposal shown; Keep applies it | Works with rules engine (tests, browser) | Pass | — |
| SC-025 | Chat | Chat while the model provider is down | Fast fallback | Breaker opens after 3 failures: 20 answers from the rules in < 2 s with no network calls (#55) | Pass | AI-002 |
| SC-026 | Scan | Scan a monument photo (mock) | Recognised with place info | Recognised (tests, browser) | Pass | — |
| SC-027 | Scan | Slow vision model during a scan | Other requests unaffected | GET /health max 7 ms during 5 scans against an 8 s vision model (was 32 s) (#58) | Pass | BE-002 |
| SC-028 | Sharing | Open a shared trip link anonymously | Read-only trip | Works (tests, browser) | Pass | — |
| SC-029 | Booking | Book an offer, company confirms, traveler pays (fake) | Paid booking | Paid, re-tested with production settings and DEMO_MODE=true on a scratch database | Pass | SEC-001 |
| SC-030 | Payments | Call fake-complete in production configuration | 404 | 404 with PAYMENT_PROVIDER=paymob (#30, integration run) | Pass | SEC-001 |
| SC-031 | Payments | Paymob sandbox payment end to end | Paid booking | Not run: no real payments at launch (owner decision 2026-12-12); adapter checked against Paymob's docs (#47) | Blocked | BE-009 |
| SC-032 | Payments | Paymob callback with a different amount | Rejected | Signed callback with another amount or currency changes nothing and is logged (#47) | Pass | BE-008 |
| SC-033 | Payments | Paymob callback with bad HMAC | 403 | 403 (tests) | Pass | — |
| SC-034 | Payments | Pay after the check-in date passed | 409 | 409 "This booking has expired: The check-in day has passed" (#50) | Pass | BL-002 |
| SC-035 | Payments | Payment arrives after the traveler cancelled | Refund | Refunded (tests) | Pass | — |
| SC-036 | Booking | Double-click Book | One booking | Second click returns the first booking (200); 5 copies at once over 2 workers → one booking (#49) | Pass | BE-004 |
| SC-037 | Booking | Cancel and payment callback at the same time | Consistent final state | Payment during cancel waits for the lock and is refunded; reject during payment gets 409 (#48, two-session tests) | Pass | BE-003 |
| SC-038 | Booking | Pending request older than a week | Expired | Expired after 24 hours, both sides emailed, late confirm 409 (#50) | Pass | BL-002 |
| SC-039 | Booking | Company cancels a paid booking | Refund flow | Company cancels with a reason; traveler refunded in full and emailed (#51) | Pass | BL-003 |
| SC-040 | Booking | Another traveler's booking by id | 404 | 404 (tests) | Pass | — |
| SC-041 | Reviews | Review a company without a booking | 403 | 403 unless a paid booking with the company whose stay has ended (#40) | Pass | BL-001 |
| SC-042 | Reviews | Second review by creating a new trip | Rejected | 409: one review per booking (#40) | Pass | BL-001 |
| SC-043 | Company | Register with a 41-character phone | 422 | 422; no file left on disk (#34) | Pass | SEC-015, BE-007 |
| SC-044 | Company | Pending company cannot publish offers | 403 | 403 (tests) | Pass | — |
| SC-045 | Admin | Non-admin calls /admin/stats | 403 | 403 (tests) | Pass | — |
| SC-046 | Admin | Approve/suspend company leaves audit record | Audit row | Rows with actor and before/after (re-test after #74; tests/test_audit.py, integration run) | Pass | SEC-014 |
| SC-047 | Health | GET /health with the database stopped | 503 on readiness | /health 200, /health/ready 503 `database: down` (re-test after #68, integration run) | Pass | REL-001 |
| SC-048 | Logging | App INFO logs appear in output | Structured log lines | JSON lines with request ids in production settings (re-test after #66, integration run) | Pass | OBS-001 |
| SC-049 | Tests | Run pytest with DATABASE_URL pointing at a real DB | Refuses, data untouched | Refused before connecting; an exported DATABASE_URL is ignored (#35) | Pass | DB-001 |
| SC-050 | Privacy | Delete my account | Account and data removed | 204; account, trips, scans and files gone, bookings anonymised (re-test after #77; integration run) | Pass | PRIV-002 |
| SC-051 | Privacy | Find privacy policy and terms | Linked pages | /privacy, /terms, /refunds linked from the footer, sign-up and booking (re-test after #79; browser) | Pass | PRIV-001 |
| SC-052 | Frontend | Colour contrast (axe WCAG AA) on landing, sign-in, plan, trip, hotels, bookings | 0 violations | 34 contrast violations in total | Fail | FE-001 |
| SC-053 | Frontend | Phone width 390 px on traveler screens | No horizontal scroll | No overflow found on screens visited | Pass | — |
| SC-054 | Frontend | Sign out in one tab, act in another | Other tab signed out | Other tab follows at once through the storage event (#42, browser check) | Pass | FE-004 |
| SC-055 | Frontend | Arabic / RTL interface | Available | English only | Fail | FE-002 |
| SC-056 | Load | 10 concurrent users (cheap reads) | p95 < 500 ms | Re-measured at 20 concurrency (#64): /landing p95 62 ms (cached), /hotels p95 145 ms (local) | Pass | PERF-001 |
| SC-057 | Load | 100 concurrent users | p95 < 500 ms | Not measured (estimate only in 07) | Not Tested | PERF-005, QA-004 |
| SC-058 | Load | 1,000 concurrent users | p95 < 800 ms, < 1% errors | Not measured; needs AWS staging | Not Tested | PERF-005, AWS-001 |
| SC-059 | Load | 10,000 concurrent users | Autoscaling holds SLO | Not measured; architecture changes needed first | Not Tested | PERF-005 |
| SC-060 | Load | Burst of 10 concurrent logins | p95 < 1 s | p95 1.3 s at 10 concurrent on a 2 vCPU machine (local, #64); bcrypt cost 12 by design, ~4 sign-ins/s per core: re-test on staging hardware | Fail | PERF-001 |
| SC-061 | AI | Real model quality (search, chat, Q&A, scan) | Meets target accuracy | No model key during the audit | Blocked | AI-004 |
| SC-062 | Email | Booking emails through real SMTP/SES | Delivered | Queued and retried by the worker against a closed SMTP port, then listed for the admin (#71); real SES delivery not tried | Blocked | AWS-006 |
| SC-063 | Backup | Restore the database from backup | Restored within RTO | No backup setup | Blocked | DB-005 |
| SC-064 | Payments | Start production with one Paymob key missing | Startup refused, key named | Refused: "missing: PAYMOB_HMAC_SECRET" (integration run) | Pass | SEC-001 |
| SC-065 | Payments | Production with fake payments and no DEMO_MODE | Startup refused | Refused (integration run) | Pass | SEC-001 |
| SC-066 | Setup | Live server: full seed, --catalog, create_admin | Sample data refused; catalog and a private admin | Refused; 9 cities, 39 places, no companies; admin signs in; dev admin login 401 | Pass | SEC-010 |
| SC-067 | Setup | Demo server: seed with SEED_PASSWORD on a fresh database | Sample data, no admin, seed completes | Completes: 7 sample users, 0 admins, 4 companies, 70 offers, sample trip shared (after #36; stopped at the sample trip before) | Pass | SEC-010, AI-008 |
| SC-068 | Reviews | Review with a comment under production AI settings | 201 | 201, sentiment negative for a complaint (after #36; 500 before) | Pass | AI-008 |
| SC-070 | Scan | Scan without a vision model under production settings | "Not sure", no made-up monument | not_sure, no place (live and demo) | Pass | AI-008 |
| SC-071 | Logging | Fallback logs under production settings | Feature, reason and counts; no user text | e.g. "review sentiment answered by the word-list analyser (no model version yet) reviews=1"; review text and guest name absent | Pass | AI-008 |
| SC-069 | Validation | Every request text field has a length limit | Schema-wide check passes | Passes (tests/test_input_limits.py) | Pass | BE-001 |
| SC-072 | Delivery | Build and start API, worker, migrations and web from the images (compose) | Migrations exit 0; ready behind nginx; SPA deep link served; runs as non-root | All pass in the CI images job on every PR since #90 | Pass | DEV-001 |
| SC-073 | Delivery | SIGTERM to the API while a request is in flight | The request finishes; new ones refused; exit 0 | 8 s request answered 200 after SIGTERM at 2 s (by hand); exit 0 in CI and in the integration run | Pass | REL-003 |
| SC-074 | Delivery | Image and dependency scans | No fixable HIGH/CRITICAL; no known vulnerable packages | Trivy found 9 fixable HIGH CVEs in the Debian base; fixed by OS updates in the image (#97); pip-audit and npm audit clean | Pass | DEV-002 |
| SC-075 | Delivery | Every migration up, down and up again | Clean; downgrade base leaves nothing | Pass (tests/test_migrations.py, in CI) | Pass | DEV-003 |
| SC-076 | Configuration | check_settings on the staging/prod examples and on real live-site values | Examples refused with placeholders named; real values pass | Examples exit 1 (8 placeholders); live-site values exit 0 (integration run) | Pass | DEV-004 |
| SC-077 | Configuration | ENVIRONMENT=staging with a weak JWT secret; ENVIRONMENT=qa | Both refused | Refused (integration run) | Pass | DEV-004 |
| SC-078 | Delivery | Merge to main deploys to staging; rolling deploy drops no requests | Deployed; 0 failed requests | No staging yet (Phase 8) | Blocked | DEV-002, REL-003, AWS-004 |
