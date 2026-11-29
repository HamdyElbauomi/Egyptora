# 00 — Executive Summary

> Egyptora production readiness audit · 2026-11-29 · commit a3ab873 (main) · audit only: no application code was changed.

## Recommendation: **NOT READY**

Egyptora is a well-structured, well-tested graduation-stage product: 125 backend tests pass with 93% coverage, lint and type checks are clean, there are no known vulnerable dependencies, and the main journeys (plan → trip → chat → book → pay → company confirms) work end to end on the local stack.

It is not ready for production or for a public AWS staging environment yet, because:

1. **Money:** payments default to a fake provider that any traveler can complete (SEC-001), and the real Paymob integration has never been run against Paymob (BE-009).
2. **Keys and access:** a missing JWT secret silently falls back to a value published in the repository, which allows forged admin tokens (SEC-002); the seed creates an admin with a published password (SEC-010).
3. **Data exposure:** company licence documents and traveler photos are public (SEC-006); the AI hotel-search SQL guard can be bypassed to read other tables (SEC-004); internal AI routes are public (SEC-003).
4. **Operations:** no Dockerfile, no logging configuration, no error tracking, no backups, uploads on local disk (DEV-001, OBS-001, OBS-002, DB-005, AWS-001).
5. **Legal:** no privacy policy, terms, account deletion, or disclosure that user content goes to third-party AI models (PRIV-001..PRIV-003).

The recommended next step is to close Phases 1–7 of the roadmap (18_REMEDIATION_ROADMAP.md), then deploy to AWS staging.

## Counts

93 issues: 2 Critical, 23 High, 43 Medium, 23 Low, 2 Improvement. **35 release blockers.**

| Category | Critical | High | Medium | Low | Improvement | Total | Blockers | Score |
|---|---|---|---|---|---|---|---|---|
| Backend (BE) | 0 | 3 | 4 | 3 | 0 | 10 | 4 | 66 |
| Frontend (FE) | 0 | 0 | 2 | 3 | 2 | 7 | 0 | 74 |
| Security (SEC) | 2 | 5 | 5 | 4 | 0 | 16 | 8 | 28 |
| Database (DB) | 0 | 2 | 3 | 1 | 0 | 6 | 2 | 58 |
| AI / ML (AI) | 0 | 1 | 4 | 2 | 0 | 7 | 1 | 48 |
| Performance & Scalability (PERF) | 0 | 1 | 3 | 1 | 0 | 5 | 1 | 58 |
| Business Logic (BL) | 0 | 1 | 3 | 2 | 0 | 6 | 2 | 56 |
| Testing (QA) | 0 | 0 | 3 | 2 | 0 | 5 | 1 | 64 |
| Reliability (REL) | 0 | 0 | 4 | 1 | 0 | 5 | 1 | 42 |
| Observability (OBS) | 0 | 2 | 2 | 0 | 0 | 4 | 2 | 18 |
| Code Quality (CQ) | 0 | 0 | 1 | 3 | 0 | 4 | 0 | 82 |
| DevOps / CI-CD (DEV) | 0 | 1 | 3 | 0 | 0 | 4 | 2 | 34 |
| Privacy & Compliance (PRIV) | 0 | 3 | 2 | 1 | 0 | 6 | 3 | 22 |
| AWS Deployment Readiness (AWS) | 0 | 4 | 4 | 0 | 0 | 8 | 8 | 12 |
| **All** | **2** | **23** | **43** | **23** | **2** | **93** | **35** | **49** |

## Scores (out of 100)

Rubric: 90–100 production grade · 75–89 minor gaps · 60–74 notable gaps · 40–59 major gaps · below 40 not deployable as is. Scores are the auditor's judgement from the evidence listed; they are not measurements.

| Area | Score | Evidence |
|---|---|---|
| Architecture | 68 | Clear modular monolith (app/modules/*, app/ai/*), one module per domain, typed API contract shared with the frontend (openapi-fetch). Loses points for local-disk uploads (AWS-001), AI calls on the request path (PERF-002, AI-006) and no background worker (REL-005). |
| Backend | 66 | 125 passing tests, Pydantic validation on most inputs, ownership checks on bookings/payments, role taken from the DB not the token. Loses points for 500s on over-long input (BE-001), blocking calls in async handlers (BE-002), unprotected state transitions (BE-003) and no idempotency (BE-004). |
| Frontend | 74 | TypeScript strict build, oxlint clean with --deny-warnings, typed API client, ErrorBoundary, native `<dialog>` modals, React 19 escaping. Loses points for WCAG contrast failures on every scanned page (FE-001), English only (FE-002), one 653 kB bundle (PERF-004). |
| Security | 28 | Good basics: bcrypt, parameterised ORM queries, random upload names, role re-read from DB, 0 known vulnerable dependencies (pip-audit, npm audit). Two Critical issues (fake payments SEC-001, default JWT secret SEC-002) and five High issues (public AI routes, SQL-guard bypass, no rate limits, public private documents, seeded admin). |
| Database | 58 | Alembic migrations apply cleanly and `alembic check` passes in CI, FKs everywhere, money stored as integers. Loses points for the test suite able to drop any DB (DB-001), no backup/restore plan (DB-005), 18 unindexed FKs (DB-002), one CHECK constraint in 28 tables (DB-003). |
| AI / ML | 48 | Every AI feature falls back to rules, model output is validated (labels from a list, JSON only, chat changes need the user's Keep). Loses points for no quota/cost control on free-tier models (AI-001), no retry/breaker (AI-002), RAG writes on the request path (AI-006) and no evaluation set (AI-004). |
| Performance & Scalability | 58 | Measured locally: /hotels 182 req/s, /landing 73 req/s on one worker; most endpoints use 2–12 queries. Loses points for model calls holding worker threads (PERF-002), /admin/stats at 107 queries (PERF-003), no caching, and no load test at target scale (PERF-005). |
| Business Logic | 56 | Booking state machine with price/policy snapshots, free-cancellation rules, refunds on late payment, company dashboard numbers tested. Loses points for unlimited review manipulation (BL-001), bookings that never expire / payable after check-in (BL-002), no admin/company cancellation (BL-003), misleading per-person cost (BL-004). |
| Testing | 64 | 125 backend tests, 93% line coverage, 16 frontend unit tests, CI on every PR. Loses points for no end-to-end tests (QA-001), little security testing (QA-002), shared test DB (QA-003), no load tests (QA-004). |
| Reliability | 42 | Model and email failures do not break requests (fallbacks, caught exceptions). Loses points for a health check that ignores the DB (REL-001), no error handler/request ids (REL-002), no background jobs (REL-005), lost emails (REL-004). |
| Observability | 18 | Some loggers exist in 12 modules and AI queries are recorded in nl_queries for review. No logging configuration (OBS-001), no metrics/error tracking/alerts (OBS-002), no AI usage records (OBS-003), personal data in logs (OBS-004). |
| Code Quality | 82 | ruff check and ruff format clean on 161 files, oxlint and tsc clean, docstrings explain why/then on every route, small modules. Minor duplication (CQ-003), unpinned Python dependencies (CQ-002), dead settings (CQ-001). |
| DevOps / CI-CD | 34 | GitHub Actions runs lint, migrations check, tests and build on every PR. No Dockerfile or production server config (DEV-001), no deploy/scan stages (DEV-002), manual migrations (DEV-003), no environment separation (DEV-004). |
| Privacy & Compliance | 22 | Shared trips hide owner and budget; passwords hashed. No privacy policy/terms/consent (PRIV-001), no account deletion/export (PRIV-002), user content sent to free-tier third-party models without disclosure (PRIV-003), no retention (PRIV-004). |
| AWS Deployment Readiness | 12 | The app reads configuration from environment variables and uses PostgreSQL 16, both portable to AWS. Nothing else exists yet: no images, no IaC, no S3 storage, no secrets management, no monitoring (AWS-001..AWS-008). |
| **Overall (mean of the 15 areas)** | **49** | Simple mean. The recommendation is driven by the release blockers, not by this number. |

## Release blockers (35)

- **SEC-001** (Critical) — Fake payment provider is the default and the silent fallback
- **SEC-002** (Critical) — No production settings validation: default JWT secret, AI mock, exposed AI routes
- **AI-001** (High) — No cost control or per-user quota for model calls; free-tier model in production config
- **AWS-001** (High) — Uploads stored on the local filesystem (not stateless)
- **AWS-002** (High) — Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned
- **AWS-003** (High) — Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF
- **AWS-005** (High) — Secrets management
- **BE-001** (High) — Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500
- **BE-002** (High) — Blocking calls inside async endpoints stall the whole worker
- **BE-009** (High) — Paymob integration not verified against Paymob (only a mocked API)
- **BL-001** (High) — Anyone can post unlimited reviews and move a company's trust score
- **DB-001** (High) — Running the test suite against a non-test database drops all its tables
- **DB-005** (High) — Backup, restore and retention not defined
- **DEV-001** (High) — No Dockerfile or production build for the API and frontend
- **OBS-001** (High) — Logging is not configured; no structured logs or request ids
- **OBS-002** (High) — No error tracking, metrics or alerting
- **PERF-002** (High) — Model calls hold threadpool threads for up to 25 s
- **PRIV-001** (High) — No privacy policy, terms of service, cookie/consent or refund policy pages
- **PRIV-002** (High) — No account deletion or data export
- **PRIV-003** (High) — User content is sent to a third-party AI provider on free-tier models
- **SEC-003** (High) — Internal AI endpoints are public and unauthenticated
- **SEC-004** (High) — NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names)
- **SEC-005** (High) — No rate limiting or brute-force protection anywhere
- **SEC-006** (High) — Company license documents and traveler scan photos are publicly readable
- **SEC-010** (High) — Seed script creates an admin with a published password; no safe first-admin bootstrap
- **AWS-004** (Medium) — Compute: container service, autoscaling and health checks
- **AWS-006** (Medium) — Email sending service (SES) and domain authentication
- **AWS-007** (Medium) — No Infrastructure as Code, IAM least-privilege or cost plan
- **AWS-008** (Medium) — Monitoring and logs in AWS
- **BE-008** (Medium) — Paymob callback does not verify amount and currency
- **BL-002** (Medium) — Bookings never expire; payment allowed after the stay date
- **DEV-004** (Medium) — No environment separation (dev/staging/prod configuration)
- **QA-001** (Medium) — No end-to-end tests in CI for the main journeys
- **REL-001** (Medium) — Health check does not check the database or dependencies
- **SEC-013** (Medium) — No email verification and no password reset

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

All 35 release blockers above, plus the gates in 18_REMEDIATION_ROADMAP.md: Paymob sandbox flow passing, staging load test at launch load, restore drill, approved legal pages. Checklist: 20_PRODUCTION_RELEASE_CHECKLIST.md.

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
| 17_SCENARIO_TEST_MATRIX.md | 63 scenarios with results |
| 18_REMEDIATION_ROADMAP.md | Fix order in 9 phases |
| 19_AUDIT_COVERAGE.md | What was inspected and how |
| 20_PRODUCTION_RELEASE_CHECKLIST.md | Go-live checklist |
