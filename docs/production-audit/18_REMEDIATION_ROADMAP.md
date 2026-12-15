# 18 — Remediation Roadmap

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Fix in this order. Each phase lists issue IDs; work them one by one and close each with its acceptance criteria. Effort: Small ≈ under a day, Medium ≈ 1–3 days, Large ≈ a week or more (one developer).

## Phase 1 — Stop-ship: money and keys

Remove the ways to get free bookings or forge admin access, and stop the 500s. 7 issues, 7 release blockers. **Status: Complete** (7 of 7 resolved).

The six planned issues and AI-008, which the Phase 1 re-audit found (an interaction between SEC-002 and the AI settings), are resolved and verified together (21_PHASE1_COMPLETION_REPORT.md).

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | SEC-001 | Fake payment provider is the default and the silent fallback | Critical | Yes | Small | SEC-002 | Resolved (#30) |
| 2 | SEC-002 | No production settings validation: default JWT secret, AI mock, exposed AI routes | Critical | Yes | Small | None | Resolved (#29) |
| 3 | SEC-010 | Seed script creates an admin with a published password; no safe first-admin bootstrap | High | Yes | Small | SEC-002 | Resolved (#31, #32) |
| 4 | SEC-003 | Internal AI endpoints are public and unauthenticated | High | Yes | Small | SEC-002 | Resolved (#33) |
| 5 | BE-001 | Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 | High | Yes | Small | None | Resolved (#34) |
| 6 | DB-001 | Running the test suite against a non-test database drops all its tables | High | Yes | Small | None | Resolved (#35) |
| 7 | AI-008 | With production AI settings, trip planning and review analysis return 500 | High | Yes | Small | SEC-002 | Resolved (#36) |

## Phase 2 — Access control and data exposure

Close data leaks and abuse paths before any public traffic. 9 issues, 5 release blockers. **Status: Complete** (9 of 9 resolved).

All nine are resolved and verified together (22_PHASE2_COMPLETION_REPORT.md). FE-004 (Phase 9) was resolved with SEC-007.

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | SEC-004 | NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names) | High | Yes | Medium | AI-003 | Resolved (#37) |
| 2 | SEC-006 | Company license documents and traveler scan photos are publicly readable | High | Yes | Medium | AWS-001 | Resolved (#38) |
| 3 | SEC-005 | No rate limiting or brute-force protection anywhere | High | Yes | Medium | AWS-004 | Resolved (#39) |
| 4 | BL-001 | Anyone can post unlimited reviews and move a company's trust score | High | Yes | Small | None | Resolved (#40) |
| 5 | SEC-013 | No email verification and no password reset | Medium | Yes | Medium | REL-004 | Resolved (#41) |
| 6 | SEC-007 | Access and refresh tokens cannot be revoked; password change keeps old sessions alive | Medium | No | Medium | None | Resolved (#42) |
| 7 | SEC-012 | Account enumeration and timing differences on login/registration | Low | No | Small | SEC-005 | Resolved (#45) |
| 8 | SEC-015 | Company sign-up form fields not validated (website, phone) | Low | No | Small | BE-001 | Resolved (#44) |
| 9 | SEC-017 | API docs (/docs, /redoc, /openapi.json) are public in production | Low | No | Small | SEC-002 | Resolved (#43) |

## Phase 3 — Payments and bookings correctness

Make every money path verified, atomic and recoverable. 10 issues, 3 release blockers. **Status: Complete** (10 of 10 resolved).

All ten are resolved and verified together (23_PHASE3_COMPLETION_REPORT.md). BE-009 within the owner decision below: checked against Paymob's documentation; the sandbox run is still required before real payments are switched on.

**Owner decision (2026-12-12):** the launch takes no real payments. Live payments stay switchable (the Paymob code and the production checks remain), but they are not run against Paymob for now; the demo keeps fake payments (DEMO_MODE). BE-009 is therefore verified with Paymob's documented callback format and HMAC in tests, not with the Paymob sandbox, and the "Paymob sandbox flow passing" gate applies only when real payments are switched on.

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | BE-009 | Paymob integration not verified against Paymob (only a mocked API) | High | Yes | Medium | SEC-001 | Resolved (#47) |
| 2 | BE-008 | Paymob callback does not verify amount and currency | Medium | Yes | Small | BE-009 | Resolved (#47) |
| 3 | BE-003 | Booking status changes are not protected against concurrent updates | Medium | No | Medium | None | Resolved (#48) |
| 4 | BE-004 | No idempotency for booking creation and payment start | Medium | No | Small | None | Resolved (#49) |
| 5 | BL-002 | Bookings never expire; payment allowed after the stay date | Medium | Yes | Medium | REL-005 | Resolved (#50, #51) |
| 6 | BL-003 | No company-side cancellation, no admin intervention on bookings | Medium | No | Medium | SEC-014 | Resolved (#51) |
| 7 | BE-010 | Refund failure leaves a paid booking for a closed request without alert | Low | No | Small | OBS-002 | Resolved (#52) |
| 8 | BL-004 | Trip cost shown 'per person' counts a whole room per night | Medium | No | Small | None | Resolved (#53) |
| 9 | BL-005 | Server 'today' is UTC while the business runs on Egypt time | Low | No | Small | None | Resolved (#46) |
| 10 | BL-006 | Trip totals follow live offer prices, and deleting an offer silently changes trips | Low | No | Medium | None | Resolved (#54) |

## Phase 4 — AI and performance robustness

Keep the API responsive when models are slow, and control model cost. 10 issues, 3 release blockers. **Status: Complete for this phase** (9 of 10 resolved; all 3 release blockers resolved).

Verified together in 24_PHASE4_COMPLETION_REPORT.md. PERF-001 is partly addressed (#64: caching, a load-test script, measured numbers); its acceptance criterion is a load test in staging, so it moves to the Phase 8 gates.

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | BE-002 | Blocking calls inside async endpoints stall the whole worker | High | Yes | Small | PERF-002 | Resolved (#58) |
| 2 | PERF-002 | Model calls hold threadpool threads for up to 25 s | High | Yes | Medium | BE-002, AI-002 | Resolved (#57) |
| 3 | AI-001 | No cost control or per-user quota for model calls; free-tier model in production config | High | Yes | Medium | SEC-003, SEC-005 | Resolved (#59) |
| 4 | AI-002 | Model calls have no retry, backoff or circuit breaker | Medium | No | Small | PERF-002 | Resolved (#55) |
| 5 | AI-003 | Prompt injection can steer AI-written SQL and chat proposals | Medium | No | Medium | SEC-004 | Resolved (#60) |
| 6 | AI-006 | RAG index refresh runs on the request path | Medium | No | Small | None | Resolved (#56) |
| 7 | PERF-003 | N+1 query patterns on list endpoints | Medium | No | Small | None | Resolved (#63) |
| 8 | DB-002 | Foreign keys without indexes | Medium | No | Small | None | Resolved (#61) |
| 9 | DB-006 | Default connection pool sizing, no statement timeout for normal queries | Low | No | Small | PERF-005 | Resolved (#62) |
| 10 | PERF-001 | Single worker measured: ~73 req/s on the landing endpoint, ~6 logins/s | Medium | No | Medium | QA-004 | Open (partly #64; staging load test in Phase 8) |

## Phase 5 — Observability and reliability

See and recover from failures in production. 10 issues, 3 release blockers. **Status: Complete in the app** (9 of 10 resolved; 2 of 3 release blockers resolved).

Verified together in 25_PHASE5_COMPLETION_REPORT.md. OBS-002 is built in the app (#72: Sentry behind SENTRY_DSN, business events, the alarm list); its acceptance criterion is an alarm firing in staging, so it moves to the Phase 8 gates with AWS-008. Owner decisions: Sentry + CloudWatch; a jobs table in Postgres + a worker.

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | OBS-001 | Logging is not configured; no structured logs or request ids | High | Yes | Small | None | Resolved (#66, #75) |
| 2 | OBS-002 | No error tracking, metrics or alerting | High | Yes | Medium | OBS-001 | Open (app side in #72; staging alarm drill in Phase 8) |
| 3 | REL-001 | Health check does not check the database or dependencies | Medium | Yes | Small | None | Resolved (#68) |
| 4 | REL-002 | No global error handling or consistent error format for unexpected errors | Medium | No | Small | OBS-001 | Resolved (#67) |
| 5 | REL-005 | No background job runner | Medium | No | Medium | None | Resolved (#70) |
| 6 | REL-004 | Email delivery has no retry and failures are only logged | Medium | No | Medium | BE-005 | Resolved (#71) |
| 7 | BE-005 | Emails are sent synchronously inside the request | Medium | No | Medium | REL-004 | Resolved (#71) |
| 8 | OBS-003 | AI usage and cost are not recorded | Medium | No | Small | AI-001 | Resolved (#73) |
| 9 | OBS-004 | Personal data in logs | Medium | No | Small | PRIV-001 | Resolved (#69, #75) |
| 10 | SEC-014 | No audit trail for admin and company actions | Medium | No | Medium | OBS-001 | Resolved (#74) |

## Phase 6 — Privacy and legal

Meet the minimum legal bar for personal data and payments. 9 issues, 3 release blockers. **Status: Complete in the app** (8 of 9 resolved; 2 of 3 release blockers resolved).

Verified together in 26_PHASE6_COMPLETION_REPORT.md. PRIV-003 has its disclosure and AI off switch (#80); its acceptance also asks for a review of the AI provider's terms, which waits for the production model (NVIDIA key pending). Owner decisions: contact egyptora1@gmail.com, texts are drafts until a lawyer reviews them; immediate deletion, refused while a paid stay is ahead; scan photos for training only with opt-in; the retention periods; disclosure plus opt-out for AI; share links without notes by default, with optional expiry; photo sources to confirm.

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | PRIV-001 | No privacy policy, terms of service, cookie/consent or refund policy pages | High | Yes | Medium | None | Resolved (#79) |
| 2 | PRIV-002 | No account deletion or data export | High | Yes | Medium | DB-004 | Resolved (#77) |
| 3 | PRIV-003 | User content is sent to a third-party AI provider on free-tier models | High | Yes | Small | AI-001, PRIV-001 | Open (disclosure and opt-out in #80; provider terms review when the production model is chosen) |
| 4 | DB-004 | Deleting a user cascades away payments and bookings (financial records) | Medium | No | Small | PRIV-002 | Resolved (#76) |
| 5 | PRIV-004 | No data retention rules | Medium | No | Medium | REL-005, DB-005 | Resolved (#70, #82) |
| 6 | PRIV-005 | Scan photos kept with EXIF metadata and reused for training without consent | Medium | No | Small | SEC-011 | Resolved (#81) |
| 7 | SEC-011 | Uploaded file type is trusted from the client header | Low | No | Small | SEC-006 | Resolved (#81) |
| 8 | SEC-016 | Shared-trip links never expire and expose private notes | Low | No | Small | None | Resolved (#83) |
| 9 | PRIV-006 | Licences of bundled photos and AI-generated imagery not documented | Low | No | Small | None | Resolved (#84) |

## Phase 7 — Build and delivery pipeline

Reproducible images and a pipeline that can deploy. 7 issues, 2 release blockers. **Status: Complete in the app** (3 of 7 resolved).

CQ-002, DEV-003 and CQ-001 are resolved. DEV-001, REL-003, DEV-004 and DEV-002 are built and checked in CI; their acceptance criteria need staging, so they close in Phase 8 (27_PHASE7_COMPLETION_REPORT.md).

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | DEV-001 | No Dockerfile or production build for the API and frontend | High | Yes | Medium | CQ-002 | Open (image built, migrated and smoke-tested in CI in #90; staging run in Phase 8) |
| 2 | CQ-002 | Dependencies are unpinned | Medium | No | Small | DEV-001 | Resolved (#86) |
| 3 | REL-003 | No graceful shutdown/production server configuration | Low | No | Small | DEV-001 | Open (server command and graceful shutdown in #94; rolling-deploy test in Phase 8) |
| 4 | DEV-004 | No environment separation (dev/staging/prod configuration) | Medium | Yes | Small | SEC-002 | Open (environments and settings checks in #95; staging and prod settings from Secrets Manager in Phase 8) |
| 5 | DEV-002 | CI has no deployment, image build or security scanning stages | Medium | No | Medium | DEV-001 | Open (build, scan and publish in #97, #98; staging deploy in Phase 8) |
| 6 | DEV-003 | Migrations are run by hand; no rollback procedure | Medium | No | Small | DEV-002 | Resolved (#90, #96) |
| 7 | CQ-001 | `environment` setting and other dead configuration | Low | No | Small | SEC-002 | Resolved (#99) |

## Phase 8 — AWS staging, then production

Provision infrastructure as code, deploy to staging, prove it with tests. 14 issues, 10 release blockers. **Status: Not started** (0 of 14 resolved).

Phase 7 leaves these for staging: run the image with migrations (DEV-001), a deploy job from main via GitHub OIDC (DEV-002), settings from Secrets Manager (DEV-004), a rolling deploy with no failed requests (REL-003).

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | AWS-007 | No Infrastructure as Code, IAM least-privilege or cost plan | Medium | Yes | Large | None | Open |
| 2 | AWS-005 | Secrets management | High | Yes | Small | SEC-002 | Open |
| 3 | AWS-002 | Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned | High | Yes | Medium | AWS-007 | Open |
| 4 | AWS-001 | Uploads stored on the local filesystem (not stateless) | High | Yes | Medium | SEC-006 | Open |
| 5 | AWS-003 | Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF | High | Yes | Medium | AWS-007 | Open |
| 6 | AWS-004 | Compute: container service, autoscaling and health checks | Medium | Yes | Medium | DEV-001, REL-001 | Open |
| 7 | AWS-006 | Email sending service (SES) and domain authentication | Medium | Yes | Small | REL-004 | Open |
| 8 | AWS-008 | Monitoring and logs in AWS | Medium | Yes | Small | OBS-001, OBS-002 | Open |
| 9 | DB-005 | Backup, restore and retention not defined | High | Yes | Medium | AWS-002 | Open |
| 10 | FE-003 | API base URL is hard-wired to the same origin | Low | No | Small | AWS-003 | Open |
| 11 | SEC-009 | No security headers (HSTS, CSP, X-Content-Type-Options, frame protection) | Medium | No | Small | AWS-003 | Open |
| 12 | QA-001 | No end-to-end tests in CI for the main journeys | Medium | Yes | Medium | None | Open |
| 13 | QA-004 | No load or performance tests | Medium | No | Medium | PERF-005 | Open |
| 14 | PERF-005 | No capacity model for 1,000–10,000 concurrent users | Medium | No | Medium | QA-004 | Open |

## Phase 9 — Hardening and improvements

Quality, accessibility and scale work after launch blockers are gone. 19 issues, 0 release blockers. **Status: Not started** (0 of 19 resolved).

| Order | Issue ID | Title | Severity | Blocker | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|
| 1 | SEC-008 | Tokens stored in localStorage with no Content-Security-Policy | Medium | No | Medium | SEC-007, SEC-009 | Open |
| 2 | FE-001 | Text colour contrast below WCAG AA on several screens | Medium | No | Small | None | Open |
| 3 | FE-002 | English-only interface for an Egyptian/Arabic audience | Medium | No | Large | None | Open |
| 4 | FE-004 | Sign-out in one tab is not reflected in other tabs | Low | No | Small | None | Resolved (#42) |
| 5 | FE-005 | Payment result page polls forever if the provider callback never arrives | Low | No | Small | BE-009 | Open |
| 6 | FE-006 | No share previews or basic SEO metadata | Improvement | No | Small | None | Open |
| 7 | FE-007 | Admin delete uses the browser confirm() dialog | Improvement | No | Small | None | Open |
| 8 | PERF-004 | Frontend ships one 653 kB JavaScript bundle | Low | No | Small | None | Open |
| 9 | DB-003 | Business rules exist only in Pydantic, not in the database | Medium | No | Small | None | Open |
| 10 | QA-002 | Security behaviour is largely untested | Medium | No | Medium | SEC-* | Open |
| 11 | QA-003 | Test isolation: one shared database for the whole session | Low | No | Medium | DB-001 | Open |
| 12 | QA-005 | Coverage gaps in money and model code paths | Low | No | Small | None | Open |
| 13 | AI-004 | No evaluation set for AI quality (search, chat, Q&A, recognition, RAG) | Medium | No | Medium | None | Open |
| 14 | AI-005 | Monument recognition confidence is self-reported by the model | Low | No | Medium | AI-004 | Open |
| 15 | AI-007 | Vector search is a full scan in Python with JSON vectors | Low | No | Medium | None | Open |
| 16 | BE-006 | Registration race returns 500 instead of 409 | Low | No | Small | None | Open |
| 17 | BE-007 | Uploaded file written before the database commit (orphans) | Low | No | Small | AWS-001 | Open |
| 18 | CQ-003 | Repeated label maps and formatting logic in the frontend | Low | No | Small | None | Open |
| 19 | CQ-004 | Placeholder photos chosen by name heuristics | Low | No | Small | PRIV-006 | Open |

## Gates

- **Gate to AWS staging:** every release blocker in Phases 1–7 is closed, plus AWS-001, AWS-002, AWS-003, AWS-005 and AWS-007 for the staging stack.
- **Gate to production:** every release blocker is closed, the Paymob sandbox flow passes (BE-009), a staging load test at the expected launch load passes (QA-004), a restore drill is done (DB-005), and the legal pages are approved (PRIV-001).
