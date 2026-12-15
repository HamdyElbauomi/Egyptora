# 00 — Executive Summary

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

## Status after Phase 7 (2026-12-15, main 999da73)

**Phase 7 is complete in the app.** Three of its seven issues are resolved and verified: CQ-002 (#86), DEV-003 (#90, #96) and CQ-001 (#99). The other four are built and checked in CI, but their acceptance criteria need staging, so they close in Phase 8: DEV-001 (#90), REL-003 (#94), DEV-004 (#95) and DEV-002 (#97, #98). Its two release blockers (DEV-001, DEV-004) stay open until then.

All checks pass on main (561 backend tests, 96% coverage; 21 frontend tests; pip-audit, npm audit and the image scans clean), and the integration run with Phases 1–7 together is clean (27_PHASE7_COMPLETION_REPORT.md).

What changed:
- **Dependencies:** exact versions with hashes in lock files; Dependabot opens update PRs.
- **Images:** one image for the API, the worker and migrations, and one for the web app (nginx). Non-root, no secrets inside, OS security updates applied. `docker compose --profile app up` runs the whole app.
- **Server:** workers, keep-alive and a graceful stop on SIGTERM, so requests in flight finish during a deploy.
- **Environments:** dev, test, staging and prod; staging gets the production checks; a script checks a settings file before it reaches a server.
- **Migrations:** each one goes up and down in CI; they run as their own step before the new version; a release and rollback runbook.
- **CI:** coverage floor, dependency audits, image scans, and the images published to GHCR from main.

The re-audit found four problems, all fixed before the phase ended:
- The first image scan found nine fixable HIGH CVEs in the Debian base image (glibc, OpenSSL, zstd): the images now apply OS security updates (#97).
- The Trivy action's older tags were hijacked in March 2026 (GHSA-69fq-xp46-6x23): it is pinned to the immutable v0.36.0 release (#97).
- GHCR refused a new package's first push once: the publish step retries (#98).
- The integration script's server processes outlived the script, so a stale server could answer a later check. The script now stops the server itself (local script, not app code).

No regression in Phases 1–6. 95 issues: 56 resolved, 39 open. **14 open release blockers**, in AWS, backups and end-to-end tests, the staging runs of DEV-001 and DEV-004, plus the OBS-002 staging drill and the PRIV-003 provider review. The recommendation stays **NOT READY**.

## Status after Phase 6 (2026-12-14, main 41706e1)

**Phase 6 is complete in the app.** Eight of its nine issues are resolved and verified: DB-004 (#76), PRIV-002 (#77), PRIV-001 (#79), SEC-011 and PRIV-005 (#81), PRIV-004 (#82), SEC-016 (#83) and PRIV-006 (#84). Two of its three release blockers are closed (PRIV-001, PRIV-002).

PRIV-003 has its disclosure and an AI off switch (#80). Its acceptance also asks for a review of the AI provider's terms, which waits for the production model (the NVIDIA key is pending).

All checks pass on main (555 backend tests, 96% coverage; 21 frontend tests), and the integration run with Phases 1–6 together is clean (26_PHASE6_COMPLETION_REPORT.md).

What changed:
- **Policies:** privacy policy, terms and refund policy, with consent stored by version and time (drafts until a lawyer reviews them).
- **Your data:** travelers can download everything kept about them, or delete their account at once. Bookings and payments stay for accounting without their name or phone.
- **AI:** each AI feature says what goes to the provider, and the AI can be turned off.
- **Photos:** uploads are checked by content and saved again without location or camera details; scan photos train the recognizer only with consent.
- **Retention:** each kind of data is deleted after its period.
- **Share links:** they leave private notes out and can expire.
- **Image credits:** the bundled images have a credits file.

Owner decisions applied (2026-12-13):
- contact egyptora1@gmail.com;
- immediate deletion, refused while a paid stay is ahead;
- training only with opt-in;
- the retention periods;
- disclosure plus opt-out for AI;
- notes hidden by default with optional expiry;
- photo sources to confirm.

The re-audit found two problems, both fixed before the phase ended:
- `pip-audit` flagged Pillow 12.3, which every upload now goes through, and it was raised to 13 (#85).
- A flaky chat test exposed a keyword bug: a name containing "add" was read as a request (#78).

No regression in Phases 1–5. 95 issues: 53 resolved, 42 open. **14 open release blockers**, in the delivery pipeline, AWS, backups and end-to-end tests, plus the OBS-002 staging drill and the PRIV-003 provider review. The recommendation stays **NOT READY**.

## Status after Phase 5 (2026-12-13, main 617befa)

**Phase 5 is complete in the app.** Nine of its ten issues are resolved and verified: OBS-001 (#66, #75), REL-002 (#67), REL-001 (#68), OBS-004 (#69, #75), REL-005 (#70), BE-005 and REL-004 (#71), OBS-003 (#73) and SEC-014 (#74). Two of its three release blockers are closed (OBS-001, REL-001). OBS-002 is built in the app (#72): Sentry behind SENTRY_DSN, business events as log lines and the alarm list. Its acceptance criterion is an alarm firing in staging, so it moves to the Phase 8 gates. All checks pass on main (529 backend tests, 96% coverage; 21 frontend tests), and the integration run with Phases 1–5 together is clean (25_PHASE5_COMPLETION_REPORT.md).

What changed:
- **Logs:** JSON lines with a request id, one line per request. An unexpected error answers with a code the user can quote, and that code finds the log line and the Sentry event.
- **Health:** a readiness check that fails when the database is down or the migrations haven't run.
- **Background work:** a job worker runs booking expiry every 15 minutes and a daily clean-up. Emails are queued and retried; those that still fail are listed for the admin to retry.
- **Privacy:** no email addresses, email text, share tokens or guest names in the logs.
- **AI:** model usage shows answer time and an estimated cost.
- **Accountability:** every admin and company action leaves an append-only audit row.

Owner decisions applied: Sentry + CloudWatch; a jobs table in Postgres + a worker.

The re-audit found one gap, fixed before the phase ended: the server's own access log still printed raw paths, including a share token (#75). No regression in Phases 1–4.

95 issues: 45 resolved, 50 open. **16 open release blockers**, in backups, end-to-end tests, privacy, the delivery pipeline and AWS, plus the OBS-002 staging drill. The recommendation stays **NOT READY**.

## Status after Phase 4 (2026-12-13, main 93856ce)

**Phase 4 is complete for its release blockers.** Nine of its ten issues are resolved and verified, including all three blockers: AI-002 (#55), AI-006 (#56), PERF-002 (#57), BE-002 (#58), AI-001 (#59), AI-003 (#60), DB-002 (#61), DB-006 (#62) and PERF-003 (#63). PERF-001 is partly addressed (#64: public pages cached, a load-test script, measured numbers); it closes with a load test in staging (Phase 8). All checks pass on main (479 backend tests, 96% coverage; 21 frontend tests) and the integration run with Phases 1–4 together is clean (24_PHASE4_COMPLETION_REPORT.md).

What changed: a slow or failing model no longer slows the rest of the app. Calls time out after 12 s, retry once, and a circuit breaker skips a provider that's down. At most 8 calls wait at once per worker, no database connection is held while they wait, and blocking routes run in threads. Model use is counted and capped per day, with an admin view. Model text is checked for injected links, contacts and invented numbers. Every foreign key has an index, the pool and statement timeout are configured, list endpoints run a fixed number of queries, and the public pages are cached.

Measured on one local worker with a model that answers in 8 s: a normal request during 40 AI questions at once waited 29 s at worst, now 185 ms, and 37 of those questions failed with 500, now none. /health during 5 scans waited 32 s at worst, now 7 ms. /landing serves ~1,000 req/s (117 before caching; 73 at the audit).

The re-audit found no regression; a flaky test at the rate-limit window boundary was fixed (#65). 95 issues: 36 resolved, 59 open; **18 open release blockers**, all in Phases 5–8: observability and reliability, backups, end-to-end tests, privacy, the delivery pipeline and AWS. The recommendation stays **NOT READY**.

## Status after Phase 3 (2026-12-12, main 602bfde)

**Phase 3 is complete.** All ten issues on payments and bookings are resolved and verified, three of them release blockers: BL-005 (#46), BE-008 and BE-009 (#47), BE-003 (#48), BE-004 (#49), BL-002 (#50, #51), BL-003 (#51), BE-010 (#52), BL-004 (#53) and BL-006 (#54). All backend and frontend checks pass on main (399 backend tests, 96% coverage; 21 frontend tests), and the Phase 1–3 fixes were checked working together on scratch databases with live and demo production settings, both on 2 workers (23_PHASE3_COMPLETION_REPORT.md).

What changed for money and bookings: business dates follow Cairo time; Paymob callbacks must carry the booking's amount and currency; status changes lock the booking so two requests can't both win; double clicks don't make a second booking or payment; requests expire after 24 hours unanswered or unpaid and nothing is paid after the check-in day; companies and the admin can cancel paid bookings with a full refund; failed refunds reach the admin; trip costs show each person's share and the group total; saved trips keep the hotel price they were planned with.

Owner decisions applied: no real payments at launch (BE-009 checked against Paymob's documentation; the sandbox run is required before real payments), 24 + 24 hours (BL-002), company and admin cancellation with a full refund (BL-003), group total plus per-person share with rooms of two (BL-004).

The re-audit found one problem inside the phase, fixed before it ended: migration 0011 failed on an empty database (CI caught it in #51). No regression in Phases 1–2. 95 issues: 27 resolved, 68 open; **21 open release blockers**. The recommendation stays **NOT READY**: the remaining blockers are AI and performance, observability, privacy, the delivery pipeline and AWS (Phases 4–8).

## Status after Phase 2 (2026-12-12, main 262f7fa)

**Phase 2 is complete.** All nine issues are resolved and verified, five of them release blockers: SEC-004 (#37), SEC-006 (#38), SEC-005 (#39), BL-001 (#40), SEC-013 (#41), SEC-007 (#42), SEC-017 (#43), SEC-015 (#44) and SEC-012 (#45). FE-004 was resolved with SEC-007. All backend and frontend checks pass on main (332 backend tests, 95% coverage; 19 frontend tests), and the Phase 1 and Phase 2 fixes were checked working together on scratch databases with live (2 workers) and demo production settings (22_PHASE2_COMPLETION_REPORT.md).

What changed for access control and data exposure: AI-written SQL is checked on its parse tree and runs as a read-only database user; licences and scan photos open only through signed, expiring links; sign-in, sign-up, AI and uploads are rate-limited; only finished, paid stays can be reviewed, once; emails are confirmed and passwords can be reset; sign-out and password changes end sessions at once; production hides the API docs.

The re-audit found no regression and no new issue. 95 issues: 17 resolved, 78 open; **24 open release blockers** (none left in Security). The recommendation stays **NOT READY**: the remaining blockers are payments correctness, AI and performance robustness, observability, privacy, the delivery pipeline and AWS (Phases 3–8).

## Status after Phase 1 (2026-11-30, main 02f4f1d)

**Phase 1 is complete.** Seven release blockers are fixed and verified: SEC-001 (#30), SEC-002 (#29), SEC-010 (#31, #32), SEC-003 (#33), BE-001 (#34), DB-001 (#35) and AI-008 (#36). All backend and frontend checks pass on main (217 backend tests, 95% coverage), and the fixes were checked working together on scratch databases with live and demo production settings (21_PHASE1_COMPLETION_REPORT.md).

The Phase 1 re-audit added two issues:

- **AI-008 (High, release blocker) — fixed in #36:** SEC-002 correctly refuses AI_MOCK=true in production, but the rule-based trip planner and review sentiment only ran under AI_MOCK=true, so trip generation and reviews with comments returned 500 on any server. They now always use their rule-based versions; AI_MOCK only gives fixed sample answers and stays refused in production.
- **SEC-017 (Low) — fixed in Phase 2 (#43):** /docs was still public in production (it was a scenario under SEC-002, not part of its fix).

95 issues now: 7 resolved, 88 open; **29 open release blockers**. The recommendation stays **NOT READY**.

## Baseline recommendation (2026-11-29): **NOT READY**

Egyptora is a well-structured, well-tested graduation-stage product: 125 backend tests pass with 93% coverage, lint and type checks are clean, there are no known vulnerable dependencies, and the main journeys (plan → trip → chat → book → pay → company confirms) work end to end on the local stack.

It is not ready for production or for a public AWS staging environment yet, because:

1. **Money:** payments default to a fake provider that any traveler can complete (SEC-001), and the real Paymob integration has never been run against Paymob (BE-009).
2. **Keys and access:** a missing JWT secret silently falls back to a value published in the repository, which allows forged admin tokens (SEC-002); the seed creates an admin with a published password (SEC-010).
3. **Data exposure:** company licence documents and traveler photos are public (SEC-006); the AI hotel-search SQL guard can be bypassed to read other tables (SEC-004); internal AI routes are public (SEC-003).
4. **Operations:** no Dockerfile, no logging configuration, no error tracking, no backups, uploads on local disk (DEV-001, OBS-001, OBS-002, DB-005, AWS-001).
5. **Legal:** no privacy policy, terms, account deletion, or disclosure that user content goes to third-party AI models (PRIV-001..PRIV-003).

The recommended next step is to close Phases 1–7 of the roadmap (18_REMEDIATION_ROADMAP.md), then deploy to AWS staging.

## Counts

95 issues (93 from the baseline audit plus 2 from the Phase 1 re-audit): 2 Critical, 24 High, 43 Medium, 24 Low, 2 Improvement; 36 release blockers.

Still open: 0 Critical, 8 High, 17 Medium, 12 Low, 2 Improvement; **14 open release blockers** (after Phase 6: 14; after Phase 5: 16; after Phase 4: 18; after Phase 3: 21; after Phase 2: 24; after Phase 1: 29).

| Category | Critical | High | Medium | Low | Improvement | Total | Blockers | Resolved | Open blockers | Score (baseline → now) |
|---|---|---|---|---|---|---|---|---|---|---|
| Backend (BE) | 0 | 3 | 4 | 3 | 0 | 10 | 4 | 8 | 0 | 66 → 84 |
| Frontend (FE) | 0 | 0 | 2 | 3 | 2 | 7 | 0 | 1 | 0 | 74 → 75 |
| Security (SEC) | 2 | 5 | 5 | 5 | 0 | 17 | 8 | 15 | 0 | 28 → 78 |
| Database (DB) | 0 | 2 | 3 | 1 | 0 | 6 | 2 | 4 | 1 | 58 → 76 |
| AI / ML (AI) | 0 | 2 | 4 | 2 | 0 | 8 | 2 | 5 | 0 | 48 → 70 |
| Performance & Scalability (PERF) | 0 | 1 | 3 | 1 | 0 | 5 | 1 | 2 | 0 | 58 → 72 |
| Business Logic (BL) | 0 | 1 | 3 | 2 | 0 | 6 | 2 | 6 | 0 | 56 → 76 |
| Testing (QA) | 0 | 0 | 3 | 2 | 0 | 5 | 1 | 0 | 1 | 64 → 82 |
| Reliability (REL) | 0 | 0 | 4 | 1 | 0 | 5 | 1 | 4 | 0 | 42 → 80 |
| Observability (OBS) | 0 | 2 | 2 | 0 | 0 | 4 | 2 | 3 | 1 | 18 → 70 |
| Code Quality (CQ) | 0 | 0 | 1 | 3 | 0 | 4 | 0 | 2 | 0 | 82 → 90 |
| DevOps / CI-CD (DEV) | 0 | 1 | 3 | 0 | 0 | 4 | 2 | 1 | 2 | 34 → 72 |
| Privacy & Compliance (PRIV) | 0 | 3 | 2 | 1 | 0 | 6 | 3 | 5 | 1 | 22 → 70 |
| AWS Deployment Readiness (AWS) | 0 | 4 | 4 | 0 | 0 | 8 | 8 | 0 | 8 | 12 → 20 |
| **All** | **2** | **24** | **43** | **24** | **2** | **95** | **36** | **56** | **14** | **49 → 72** |

## Scores (out of 100)

Rubric: 90–100 production grade · 75–89 minor gaps · 60–74 notable gaps · 40–59 major gaps · below 40 not deployable as is. Scores are the auditor's judgement from the evidence listed; they are not measurements.

| Area | Baseline | Now | Evidence |
|---|---|---|---|
| Architecture | 68 | 72 | Clear modular monolith (app/modules/*, app/ai/*), one module per domain, typed API contract shared with the frontend (openapi-fetch). Slow AI work is off the request path (Phase 4) and time-based work runs in a job worker (REL-005). Loses points for local-disk uploads (AWS-001). |
| Backend | 66 | 84 | Over-long input is a 422 (BE-001); booking transitions lock their rows (BE-003); repeated requests return the first result (BE-004); Paymob callbacks check amount and currency (BE-008, BE-009); failed refunds reach the admin (BE-010); blocking work runs in threads (BE-002); emails are queued, never sent inside a request (BE-005). Every Backend blocker is resolved; the remaining Medium/Low items are open. |
| Frontend | 74 | 75 | TypeScript strict build, oxlint clean with --deny-warnings, typed API client, ErrorBoundary, native `<dialog>` modals, React 19 escaping. Loses points for WCAG contrast failures on every scanned page (FE-001), English only (FE-002), one 653 kB bundle (PERF-004). |
| Security | 28 | 78 | All eight Security release blockers are fixed and verified (Phases 1–2), plus revocable sessions (SEC-007), no enumeration by timing (SEC-012), validated company links (SEC-015), hidden API docs (SEC-017), an append-only audit trail (SEC-014), uploads checked by content and re-encoded (SEC-011) and share links without private notes, with optional expiry (SEC-016). Still open, none blocking: security headers (SEC-009) and the other Medium/Low items. |
| Database | 58 | 76 | The test suite can't drop a non-test database (DB-001); AI-written SQL runs as a read-only user (SEC-004); every foreign key has an index (DB-002); pool and statement timeout configured (DB-006); financial records survive account and hotel deletion (DB-004). Backups and a restore drill remain (DB-005). |
| AI / ML | 48 | 70 | Planning and sentiment work under production settings (AI-008); SQL-guard bypass closed (SEC-004); short timeouts, a retry and a circuit breaker (AI-002); usage counted with a daily site-wide cap and an admin view (AI-001); injected links, contacts and invented numbers refused, with an attack corpus (AI-003); the RAG index updates on save, not per question (AI-006). Still open: production model choice (NVIDIA key pending), evaluation set, monitoring of answer quality. |
| Performance & Scalability | 58 | 72 | A slow model no longer stalls other requests (PERF-002, BE-002: 29 s → 185 ms, 32 s → 7 ms in local load runs); fixed query counts on lists (PERF-003); public pages cached, /landing ~1,000 req/s on one worker (PERF-001, partly). Still open: the staging load test (PERF-001), one 670 kB bundle (PERF-004), target-scale testing (PERF-005). |
| Business Logic | 56 | 76 | Booking state machine with price/policy snapshots; reviews only from finished paid stays (BL-001); 24-hour deadlines and no payment after check-in (BL-002); company and admin cancellation with full refunds (BL-003); per-person and group trip costs with rooms of two (BL-004); Cairo business dates (BL-005); trips keep the price they were planned with (BL-006). Every Business Logic issue is resolved. |
| Testing | 64 | 82 | 561 backend tests, 96% coverage with a 94% floor in CI; 21 frontend tests. Phase 7 added the up-and-down migration test and smoke tests of the images in CI. The end-to-end script runs by hand per phase; no end-to-end or load tests in CI yet (QA-001). |
| Reliability | 42 | 80 | Readiness covers the database and migrations (REL-001); unexpected errors answer a JSON 500 with a code found in the logs (REL-002); a job worker runs expiry and clean-ups with retries (REL-005); emails are retried and failures shown to the admin (REL-004); model failures fall back fast (Phase 4); the server stops gracefully on SIGTERM (REL-003, app side). Loses points until a rolling deploy in staging drops no requests. |
| Observability | 18 | 70 | JSON logs with request ids (OBS-001); no personal data in logs (OBS-004); model usage with answer time and estimated cost (OBS-003); Sentry behind SENTRY_DSN and business events as log lines (OBS-002, app side). Loses points until CloudWatch metric filters, alarms and notifications exist and fire in staging (OBS-002, AWS-008). |
| Code Quality | 82 | 90 | ruff check and ruff format clean, oxlint and tsc clean, docstrings explain why/then on every route, small modules. Dependencies locked with hashes (CQ-002); dead helpers and constants removed (CQ-001). Minor duplication (CQ-003) and name-based placeholder photos (CQ-004) remain. |
| DevOps / CI-CD | 34 | 72 | CI builds, migrates, smoke-tests, scans and publishes the API and web images (DEV-001, DEV-002); every migration goes up and down in CI, with a rollback runbook (DEV-003); named environments with a settings check (DEV-004); locked dependencies with Dependabot (CQ-002). Loses points until a merge to main deploys to staging (Phase 8). |
| Privacy & Compliance | 22 | 70 | Policies with recorded consent (PRIV-001, drafts pending legal review), data export and account deletion (PRIV-002), retention periods applied daily (PRIV-004), no EXIF/GPS and training only with consent (PRIV-005), image credits (PRIV-006), AI providers disclosed with an off switch (PRIV-003, app side). Loses points until a lawyer approves the texts, the AI provider's terms are reviewed and the photo sources are confirmed. |
| AWS Deployment Readiness | 12 | 20 | Configuration from environment variables, checked per environment; PostgreSQL 16; images published to GHCR; staging/prod variables listed with their source. Nothing exists in AWS yet: no IaC, no S3 storage, no secrets management, no monitoring (AWS-001..AWS-008). |
| **Overall (mean of the 15 areas)** | **49** | **72** | Simple mean. The recommendation is driven by the release blockers, not by this number. |

## Release blockers (36: 22 resolved, 14 open)

- **SEC-001** (Critical) — Fake payment provider is the default and the silent fallback — Resolved (#30)
- **SEC-002** (Critical) — No production settings validation: default JWT secret, AI mock, exposed AI routes — Resolved (#29)
- **AI-001** (High) — No cost control or per-user quota for model calls; free-tier model in production config — Resolved (#59)
- **AI-008** (High) — With production AI settings, trip planning and review analysis return 500 — Resolved (#36)
- **AWS-001** (High) — Uploads stored on the local filesystem (not stateless) — Open
- **AWS-002** (High) — Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned — Open
- **AWS-003** (High) — Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF — Open
- **AWS-005** (High) — Secrets management — Open
- **BE-001** (High) — Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 — Resolved (#34)
- **BE-002** (High) — Blocking calls inside async endpoints stall the whole worker — Resolved (#58)
- **BE-009** (High) — Paymob integration not verified against Paymob (only a mocked API) — Resolved (#47, within the owner decision on payments)
- **BL-001** (High) — Anyone can post unlimited reviews and move a company's trust score — Resolved (#40)
- **DB-001** (High) — Running the test suite against a non-test database drops all its tables — Resolved (#35)
- **DB-005** (High) — Backup, restore and retention not defined — Open
- **DEV-001** (High) — No Dockerfile or production build for the API and frontend — Open (image built, migrated and smoke-tested in CI in #90; staging run in Phase 8)
- **OBS-001** (High) — Logging is not configured; no structured logs or request ids — Resolved (#66, #75)
- **OBS-002** (High) — No error tracking, metrics or alerting — Open (app side in #72; staging alarm drill in Phase 8)
- **PERF-002** (High) — Model calls hold threadpool threads for up to 25 s — Resolved (#57)
- **PRIV-001** (High) — No privacy policy, terms of service, cookie/consent or refund policy pages — Resolved (#79)
- **PRIV-002** (High) — No account deletion or data export — Resolved (#77)
- **PRIV-003** (High) — User content is sent to a third-party AI provider on free-tier models — Open (disclosure and opt-out in #80; provider terms review when the production model is chosen)
- **SEC-003** (High) — Internal AI endpoints are public and unauthenticated — Resolved (#33)
- **SEC-004** (High) — NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names) — Resolved (#37)
- **SEC-005** (High) — No rate limiting or brute-force protection anywhere — Resolved (#39)
- **SEC-006** (High) — Company license documents and traveler scan photos are publicly readable — Resolved (#38)
- **SEC-010** (High) — Seed script creates an admin with a published password; no safe first-admin bootstrap — Resolved (#31, #32)
- **AWS-004** (Medium) — Compute: container service, autoscaling and health checks — Open
- **AWS-006** (Medium) — Email sending service (SES) and domain authentication — Open
- **AWS-007** (Medium) — No Infrastructure as Code, IAM least-privilege or cost plan — Open
- **AWS-008** (Medium) — Monitoring and logs in AWS — Open
- **BE-008** (Medium) — Paymob callback does not verify amount and currency — Resolved (#47)
- **BL-002** (Medium) — Bookings never expire; payment allowed after the stay date — Resolved (#50, #51)
- **DEV-004** (Medium) — No environment separation (dev/staging/prod configuration) — Open (environments and settings checks in #95; settings from Secrets Manager in Phase 8)
- **QA-001** (Medium) — No end-to-end tests in CI for the main journeys — Open
- **REL-001** (Medium) — Health check does not check the database or dependencies — Resolved (#68)
- **SEC-013** (Medium) — No email verification and no password reset — Resolved (#41)

## What was measured vs estimated

- **Measured** (local container, 2 vCPU, one worker): test results, coverage, lint/type/build results, dependency audits, SQL queries per endpoint, throughput for /hotels, /landing and login, axe accessibility results, live probes listed in 17_SCENARIO_TEST_MATRIX.md.
- **Estimated:** everything about 100, 1,000 and 10,000 users (07_PERFORMANCE_AUDIT.md), effort sizes, scores.

## Areas that could not be verified

- Paymob payments, callbacks and refunds against Paymob's sandbox (no keys) — BE-009.
- Real AI model behaviour, accuracy and latency (no model key in the audit environment) — AI-004.
- Real email delivery (no SMTP) — AWS-006.
- Load beyond 20 concurrent requests on one worker; any AWS behaviour (nothing deployed, by instruction).
- Screen-reader and keyboard-only testing on real devices; browsers other than Chromium.
- Licences of bundled images; legal compliance (needs a lawyer) — PRIV-006, PRIV-001.

Details: 19_AUDIT_COVERAGE.md.

## Mandatory before production

The 14 open release blockers above, plus the gates in 18_REMEDIATION_ROADMAP.md: Paymob sandbox flow passing (only when real payments are switched on), staging load test at launch load, restore drill, approved legal pages. Checklist: 20_PRODUCTION_RELEASE_CHECKLIST.md.

## Optional improvements (after launch)

- SEC-011 — Uploaded file type is trusted from the client header
- SEC-012 — Account enumeration and timing differences on login/registration
- SEC-015 — Company sign-up form fields not validated (website, phone)
- SEC-016 — Shared-trip links never expire and expose private notes
- BE-006 — Registration race returns 500 instead of 409
- BE-007 — Uploaded file written before the database commit (orphans)
- BE-010 — Refund failure leaves a paid booking for a closed request without alert
- BL-005 — Server 'today' is UTC while the business runs on Egypt time
- BL-006 — Trip totals follow live offer prices, and deleting an offer silently changes trips
- DB-006 — Default connection pool sizing, no statement timeout for normal queries
- AI-005 — Monument recognition confidence is self-reported by the model
- AI-007 — Vector search is a full scan in Python with JSON vectors
- PERF-004 — Frontend ships one 653 kB JavaScript bundle
- FE-003 — API base URL is hard-wired to the same origin
- FE-004 — Sign-out in one tab is not reflected in other tabs
- FE-005 — Payment result page polls forever if the provider callback never arrives
- FE-006 — No share previews or basic SEO metadata
- FE-007 — Admin delete uses the browser confirm() dialog
- QA-003 — Test isolation: one shared database for the whole session
- QA-005 — Coverage gaps in money and model code paths
- REL-003 — No graceful shutdown/production server configuration
- CQ-001 — `environment` setting and other dead configuration
- CQ-003 — Repeated label maps and formatting logic in the frontend
- CQ-004 — Placeholder photos chosen by name heuristics
- PRIV-006 — Licences of bundled photos and AI-generated imagery not documented
- SEC-017 — API docs (/docs, /redoc, /openapi.json) are public in production

## Document index

| File | Contents |
|---|---|
| 01_ARCHITECTURE_REVIEW.md | System shape, data flows, architectural risks |
| 02_BACKEND_AUDIT.md | Backend findings |
| 03_FRONTEND_AUDIT.md | Frontend findings |
| 04_SECURITY_AUDIT.md | Security findings |
| 05_DATABASE_AUDIT.md | Database findings |
| 06_AI_AUDIT.md | AI / ML findings |
| 07_PERFORMANCE_AUDIT.md | Performance & Scalability findings |
| 08_BUSINESS_LOGIC_AUDIT.md | Business Logic findings |
| 09_TESTING_AUDIT.md | Testing findings |
| 10_RELIABILITY_AUDIT.md | Reliability findings |
| 11_OBSERVABILITY_AUDIT.md | Observability findings |
| 12_CODE_QUALITY_AUDIT.md | Code Quality findings |
| 13_DEVOPS_AUDIT.md | DevOps / CI-CD findings |
| 14_PRIVACY_COMPLIANCE_AUDIT.md | Privacy & Compliance findings |
| 15_AWS_DEPLOYMENT_READINESS.md | AWS Deployment Readiness findings |
| 16_MASTER_ISSUE_TRACKER.md | Every issue in one table |
| 17_SCENARIO_TEST_MATRIX.md | 71 scenarios with results |
| 18_REMEDIATION_ROADMAP.md | Fix order in 9 phases |
| 19_AUDIT_COVERAGE.md | What was inspected and how |
| 20_PRODUCTION_RELEASE_CHECKLIST.md | Go-live checklist |
| 21_PHASE1_COMPLETION_REPORT.md | Phase 1 re-audit and completion report |
| 22_PHASE2_COMPLETION_REPORT.md | Phase 2 re-audit and completion report |
| 23_PHASE3_COMPLETION_REPORT.md | Phase 3 re-audit and completion report |
| 24_PHASE4_COMPLETION_REPORT.md | Phase 4 re-audit and completion report |
| 25_PHASE5_COMPLETION_REPORT.md | Phase 5 re-audit and completion report |
| 26_PHASE6_COMPLETION_REPORT.md | Phase 6 re-audit and completion report |
| 27_PHASE7_COMPLETION_REPORT.md | Phase 7 re-audit and completion report |
