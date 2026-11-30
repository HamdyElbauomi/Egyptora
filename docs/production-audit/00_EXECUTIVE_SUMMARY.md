# 00 — Executive Summary

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main 02f4f1d · these documents change no application code.

## Status after Phase 1 (2026-11-30, main 02f4f1d)

**Phase 1 is complete.** Seven release blockers are fixed and verified: SEC-001 (#30), SEC-002 (#29), SEC-010 (#31, #32), SEC-003 (#33), BE-001 (#34), DB-001 (#35) and AI-008 (#36). All backend and frontend checks pass on main (217 backend tests, 95% coverage), and the fixes were checked working together on scratch databases with live and demo production settings (21_PHASE1_COMPLETION_REPORT.md).

The Phase 1 re-audit added two issues:

- **AI-008 (High, release blocker) — fixed in #36:** SEC-002 correctly refuses AI_MOCK=true in production, but the rule-based trip planner and review sentiment only ran under AI_MOCK=true, so trip generation and reviews with comments returned 500 on any server. They now always use their rule-based versions; AI_MOCK only gives fixed sample answers and stays refused in production.
- **SEC-017 (Low) — open, Phase 2:** /docs is still public in production (it was a scenario under SEC-002, not part of its fix).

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

Still open: 0 Critical, 19 High, 43 Medium, 24 Low, 2 Improvement; **29 open release blockers.**

| Category | Critical | High | Medium | Low | Improvement | Total | Blockers | Resolved | Open blockers | Score (baseline → now) |
|---|---|---|---|---|---|---|---|---|---|---|
| Backend (BE) | 0 | 3 | 4 | 3 | 0 | 10 | 4 | 1 | 3 | 66 → 70 |
| Frontend (FE) | 0 | 0 | 2 | 3 | 2 | 7 | 0 | 0 | 0 | 74 → 74 |
| Security (SEC) | 2 | 5 | 5 | 5 | 0 | 17 | 8 | 4 | 4 | 28 → 48 |
| Database (DB) | 0 | 2 | 3 | 1 | 0 | 6 | 2 | 1 | 1 | 58 → 64 |
| AI / ML (AI) | 0 | 2 | 4 | 2 | 0 | 8 | 2 | 1 | 1 | 48 → 52 |
| Performance & Scalability (PERF) | 0 | 1 | 3 | 1 | 0 | 5 | 1 | 0 | 1 | 58 → 58 |
| Business Logic (BL) | 0 | 1 | 3 | 2 | 0 | 6 | 2 | 0 | 2 | 56 → 56 |
| Testing (QA) | 0 | 0 | 3 | 2 | 0 | 5 | 1 | 0 | 1 | 64 → 70 |
| Reliability (REL) | 0 | 0 | 4 | 1 | 0 | 5 | 1 | 0 | 1 | 42 → 42 |
| Observability (OBS) | 0 | 2 | 2 | 0 | 0 | 4 | 2 | 0 | 2 | 18 → 18 |
| Code Quality (CQ) | 0 | 0 | 1 | 3 | 0 | 4 | 0 | 0 | 0 | 82 → 82 |
| DevOps / CI-CD (DEV) | 0 | 1 | 3 | 0 | 0 | 4 | 2 | 0 | 2 | 34 → 34 |
| Privacy & Compliance (PRIV) | 0 | 3 | 2 | 1 | 0 | 6 | 3 | 0 | 3 | 22 → 22 |
| AWS Deployment Readiness (AWS) | 0 | 4 | 4 | 0 | 0 | 8 | 8 | 0 | 8 | 12 → 12 |
| **All** | **2** | **24** | **43** | **24** | **2** | **95** | **36** | **7** | **29** | **49 → 51** |

## Scores (out of 100)

Rubric: 90–100 production grade · 75–89 minor gaps · 60–74 notable gaps · 40–59 major gaps · below 40 not deployable as is. Scores are the auditor's judgement from the evidence listed; they are not measurements.

| Area | Baseline | Now | Evidence |
|---|---|---|---|
| Architecture | 68 | 68 | Clear modular monolith (app/modules/*, app/ai/*), one module per domain, typed API contract shared with the frontend (openapi-fetch). Loses points for local-disk uploads (AWS-001), AI calls on the request path (PERF-002, AI-006) and no background worker (REL-005). |
| Backend | 66 | 70 | Over-long input is a 422 everywhere, enforced by a schema-wide test (BE-001). Blocking calls, races and idempotency remain. |
| Frontend | 74 | 74 | TypeScript strict build, oxlint clean with --deny-warnings, typed API client, ErrorBoundary, native `<dialog>` modals, React 19 escaping. Loses points for WCAG contrast failures on every scanned page (FE-001), English only (FE-002), one 653 kB bundle (PERF-004). |
| Security | 28 | 48 | Both Critical issues and two High issues fixed and verified together (SEC-001, SEC-002, SEC-003, SEC-010). Still High: SEC-004 SQL-guard bypass, SEC-005 no rate limits, SEC-006 public private documents. |
| Database | 58 | 64 | The test suite can no longer drop a non-test database (DB-001). Backups, indexes and constraints remain. |
| AI / ML | 48 | 52 | AI-008 fixed: planning and sentiment work under production settings from real input, scans say "not sure" instead of inventing, fallbacks are logged. Still open: cost control, retries, evaluation set, SQL-guard bypass (SEC-004). |
| Performance & Scalability | 58 | 58 | Measured locally: /hotels 182 req/s, /landing 73 req/s on one worker; most endpoints use 2–12 queries. Loses points for model calls holding worker threads (PERF-002), /admin/stats at 107 queries (PERF-003), no caching, and no load test at target scale (PERF-005). |
| Business Logic | 56 | 56 | Booking state machine with price/policy snapshots, free-cancellation rules, refunds on late payment, company dashboard numbers tested. Loses points for unlimited review manipulation (BL-001), bookings that never expire / payable after check-in (BL-002), no admin/company cancellation (BL-003), misleading per-person cost (BL-004). |
| Testing | 64 | 70 | 217 backend tests, 95% coverage; new tests for settings, seed/admin, AI routes, input limits, the DB guard and production AI settings. No end-to-end or load tests yet. |
| Reliability | 42 | 42 | Model and email failures do not break requests (fallbacks, caught exceptions). Loses points for a health check that ignores the DB (REL-001), no error handler/request ids (REL-002), no background jobs (REL-005), lost emails (REL-004). |
| Observability | 18 | 18 | Some loggers exist in 12 modules and AI queries are recorded in nl_queries for review. No logging configuration (OBS-001), no metrics/error tracking/alerts (OBS-002), no AI usage records (OBS-003), personal data in logs (OBS-004). |
| Code Quality | 82 | 82 | ruff check and ruff format clean on 161 files, oxlint and tsc clean, docstrings explain why/then on every route, small modules. Minor duplication (CQ-003), unpinned Python dependencies (CQ-002), dead settings (CQ-001). |
| DevOps / CI-CD | 34 | 34 | GitHub Actions runs lint, migrations check, tests and build on every PR. No Dockerfile or production server config (DEV-001), no deploy/scan stages (DEV-002), manual migrations (DEV-003), no environment separation (DEV-004). |
| Privacy & Compliance | 22 | 22 | Shared trips hide owner and budget; passwords hashed. No privacy policy/terms/consent (PRIV-001), no account deletion/export (PRIV-002), user content sent to free-tier third-party models without disclosure (PRIV-003), no retention (PRIV-004). |
| AWS Deployment Readiness | 12 | 12 | The app reads configuration from environment variables and uses PostgreSQL 16, both portable to AWS. Nothing else exists yet: no images, no IaC, no S3 storage, no secrets management, no monitoring (AWS-001..AWS-008). |
| **Overall (mean of the 15 areas)** | **49** | **51** | Simple mean. The recommendation is driven by the release blockers, not by this number. |

## Release blockers (36: 7 resolved, 29 open)

- **SEC-001** (Critical) — Fake payment provider is the default and the silent fallback — Resolved (#30)
- **SEC-002** (Critical) — No production settings validation: default JWT secret, AI mock, exposed AI routes — Resolved (#29)
- **AI-001** (High) — No cost control or per-user quota for model calls; free-tier model in production config — Open
- **AI-008** (High) — With production AI settings, trip planning and review analysis return 500 — Resolved (#36)
- **AWS-001** (High) — Uploads stored on the local filesystem (not stateless) — Open
- **AWS-002** (High) — Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned — Open
- **AWS-003** (High) — Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF — Open
- **AWS-005** (High) — Secrets management — Open
- **BE-001** (High) — Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 — Resolved (#34)
- **BE-002** (High) — Blocking calls inside async endpoints stall the whole worker — Open
- **BE-009** (High) — Paymob integration not verified against Paymob (only a mocked API) — Open
- **BL-001** (High) — Anyone can post unlimited reviews and move a company's trust score — Open
- **DB-001** (High) — Running the test suite against a non-test database drops all its tables — Resolved (#35)
- **DB-005** (High) — Backup, restore and retention not defined — Open
- **DEV-001** (High) — No Dockerfile or production build for the API and frontend — Open
- **OBS-001** (High) — Logging is not configured; no structured logs or request ids — Open
- **OBS-002** (High) — No error tracking, metrics or alerting — Open
- **PERF-002** (High) — Model calls hold threadpool threads for up to 25 s — Open
- **PRIV-001** (High) — No privacy policy, terms of service, cookie/consent or refund policy pages — Open
- **PRIV-002** (High) — No account deletion or data export — Open
- **PRIV-003** (High) — User content is sent to a third-party AI provider on free-tier models — Open
- **SEC-003** (High) — Internal AI endpoints are public and unauthenticated — Resolved (#33)
- **SEC-004** (High) — NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names) — Open
- **SEC-005** (High) — No rate limiting or brute-force protection anywhere — Open
- **SEC-006** (High) — Company license documents and traveler scan photos are publicly readable — Open
- **SEC-010** (High) — Seed script creates an admin with a published password; no safe first-admin bootstrap — Resolved (#31, #32)
- **AWS-004** (Medium) — Compute: container service, autoscaling and health checks — Open
- **AWS-006** (Medium) — Email sending service (SES) and domain authentication — Open
- **AWS-007** (Medium) — No Infrastructure as Code, IAM least-privilege or cost plan — Open
- **AWS-008** (Medium) — Monitoring and logs in AWS — Open
- **BE-008** (Medium) — Paymob callback does not verify amount and currency — Open
- **BL-002** (Medium) — Bookings never expire; payment allowed after the stay date — Open
- **DEV-004** (Medium) — No environment separation (dev/staging/prod configuration) — Open
- **QA-001** (Medium) — No end-to-end tests in CI for the main journeys — Open
- **REL-001** (Medium) — Health check does not check the database or dependencies — Open
- **SEC-013** (Medium) — No email verification and no password reset — Open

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

The 29 open release blockers above, plus the gates in 18_REMEDIATION_ROADMAP.md: Paymob sandbox flow passing, staging load test at launch load, restore drill, approved legal pages. Checklist: 20_PRODUCTION_RELEASE_CHECKLIST.md.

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
