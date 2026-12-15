# 20 — Production Release Checklist

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Tick each item only with evidence (PR link, test run, screenshot or runbook). Items reference the issue that must be closed.

## Release blockers

- [x] **SEC-001** — Fake payment provider is the default and the silent fallback — *done when:* With ENVIRONMENT=prod: the app refuses to start without complete Paymob settings; POST /payments/{id}/fake-complete returns 404; a booking can only become `paid` through a verified Paymob callback. — **resolved in #30, verified 2026-11-30**
- [x] **SEC-002** — No production settings validation: default JWT secret, AI mock, exposed AI routes — *done when:* Starting with ENVIRONMENT=prod and any unsafe value exits with a clear error naming the variable. — **resolved in #29, verified 2026-11-30**
- [x] **AI-001** — No cost control or per-user quota for model calls; free-tier model in production config — *done when:* Quotas enforced; usage dashboard exists; models have documented limits. — **resolved in #59, verified 2026-12-13** (production models still to choose and LLM_DAILY_LIMIT to set to their plan)
- [x] **AI-008** — With production AI settings, trip planning and review analysis return 500 — *done when:* With AI_MOCK=false and no model: trip generation, reviews with comments and review analysis succeed through the rules; scans answer "not sure" (documented); the demo seed completes. — **resolved in #36, verified 2026-11-30**
- [ ] **AWS-001** — Uploads stored on the local filesystem (not stateless) — *done when:* Two instances serve the same files; redeploy keeps them.
- [ ] **AWS-002** — Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned — *done when:* RDS reachable only from the API security group; restore drill done (DB-005).
- [ ] **AWS-003** — Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF — *done when:* HTTPS only; SPA deep links work; /api routed to ALB.
- [ ] **AWS-005** — Secrets management — *done when:* Secrets only in Secrets Manager; least-privilege access.
- [x] **BE-001** — Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 — *done when:* All listed inputs return 422; no 500 in the API log. — **resolved in #34, verified 2026-11-30**
- [x] **BE-002** — Blocking calls inside async endpoints stall the whole worker — *done when:* Concurrent /health latency stays low during a slow scan. — **resolved in #58, verified 2026-12-13**
- [x] **BE-009** — Paymob integration not verified against Paymob (only a mocked API) — *done when:* Sandbox payment, decline and refund work; recorded callback verifies. — **for a launch without real payments (owner decision 2026-12-12): checked against Paymob's documentation in #47. Before switching real payments on, the sandbox run below is required.**
- [x] **BL-001** — Anyone can post unlimited reviews and move a company's trust score — *done when:* Review without a finished paid booking → 403; second review for the same booking → 409. — **resolved in #40, verified 2026-12-12**
- [x] **DB-001** — Running the test suite against a non-test database drops all its tables — *done when:* pytest aborts with a clear message when pointed at a non-test DB. — **resolved in #35, verified 2026-11-30**
- [ ] **DB-005** — Backup, restore and retention not defined — *done when:* Restore rehearsed in staging; retention jobs running.
- [ ] **DEV-001** — No Dockerfile or production build for the API and frontend — *done when:* Image builds in CI and runs migrations + server in staging. — *images built, migrated and smoke-tested in CI and published to GHCR (#90, #97); the staging run remains (Phase 8)*
- [x] **OBS-001** — Logging is not configured; no structured logs or request ids — *done when:* Every request has a log line with request id; app INFO logs visible. — **resolved in #66 and #75, verified 2026-12-13**
- [ ] **OBS-002** — No error tracking, metrics or alerting — *done when:* Alarm fires in staging when 5xx rate rises. — *app side done in #72 (Sentry behind SENTRY_DSN, business events, alarm list in docs/operations/MONITORING.md); the staging drill remains (Phase 8)*
- [x] **PERF-002** — Model calls hold threadpool threads for up to 25 s — *done when:* Ordinary endpoints keep p95 under SLO while AI calls are slow. — **resolved in #57, verified 2026-12-13**
- [x] **PRIV-001** — No privacy policy, terms of service, cookie/consent or refund policy pages — *done when:* Pages live; consent stored per user. — **resolved in #79, verified 2026-12-14** (texts are drafts: legal approval below)
- [x] **PRIV-002** — No account deletion or data export — *done when:* Deletion removes personal data and files; export returns a JSON archive. — **resolved in #77, verified 2026-12-14**
- [ ] **PRIV-003** — User content is sent to a third-party AI provider on free-tier models — *done when:* Provider terms reviewed; privacy policy lists them. — *privacy policy lists them, notes and an AI off switch in #80; review the production provider's terms once the model is chosen*
- [x] **SEC-003** — Internal AI endpoints are public and unauthenticated — *done when:* Without admin token, every /api/v1/ai/* route returns 401/404 in prod configuration. — **resolved in #33, verified 2026-11-30**
- [x] **SEC-004** — NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names) — *done when:* Both bypass queries are rejected; with the read-only role, `SELECT 1 FROM users` fails with permission denied. — **resolved in #37, verified 2026-12-12**
- [x] **SEC-005** — No rate limiting or brute-force protection anywhere — *done when:* Exceeding configured limits returns 429; limits documented; tests cover auth and one AI route. — **resolved in #39, verified 2026-12-12**
- [x] **SEC-006** — Company license documents and traveler scan photos are publicly readable — *done when:* Unauthenticated GET of a license URL returns 401/403; owner and admin can download it. — **resolved in #38, verified 2026-12-12**
- [x] **SEC-010** — Seed script creates an admin with a published password; no safe first-admin bootstrap — *done when:* Seed exits with an error in prod; first admin can be created without known passwords. — **resolved in #31, #32, verified 2026-11-30**
- [ ] **AWS-004** — Compute: container service, autoscaling and health checks — *done when:* Rolling deploy with zero failed health checks.
- [ ] **AWS-006** — Email sending service (SES) and domain authentication — *done when:* Test emails pass SPF/DKIM.
- [ ] **AWS-007** — No Infrastructure as Code, IAM least-privilege or cost plan — *done when:* Staging fully created from code.
- [ ] **AWS-008** — Monitoring and logs in AWS — *done when:* Alarm test in staging.
- [x] **BE-008** — Paymob callback does not verify amount and currency — *done when:* Mismatched callbacks leave the payment pending and are logged. — **resolved in #47, verified 2026-12-12**
- [x] **BL-002** — Bookings never expire; payment allowed after the stay date — *done when:* Expired bookings change status automatically; /pay after check-in → 409. — **resolved in #50, #51, verified 2026-12-12**
- [ ] **DEV-004** — No environment separation (dev/staging/prod configuration) — *done when:* Staging and prod run with validated, separate settings. — *staging/prod checks, examples and `scripts.check_settings` in #95; settings from Secrets Manager remain (Phase 8)*
- [ ] **QA-001** — No end-to-end tests in CI for the main journeys — *done when:* CI fails when a journey breaks.
- [x] **REL-001** — Health check does not check the database or dependencies — *done when:* With DB down, /health/ready returns 503. — **resolved in #68, verified 2026-12-13**
- [x] **SEC-013** — No email verification and no password reset — *done when:* Users can verify and reset; tokens expire and are single use. — **resolved in #41, verified 2026-12-12**

## Configuration and secrets

- [ ] ENVIRONMENT=prod on the server, staging on staging; `python -m scripts.check_settings <file>` passes for each (#29, #95)
- [ ] JWT secret, DB credentials, Paymob keys, SMTP/SES and model key stored in Secrets Manager; development model key rotated (AWS-005)
- [ ] PAYMENT_PROVIDER=paymob with all four keys and DEMO_MODE=false; fake-complete then returns 404 (enforced since #30)
- [x] EXPOSE_AI_ROUTES=false (enforced since #29/#33); /docs and /openapi.json disabled (SEC-017, #43)
- [ ] CORS origins and FRONTEND_URL / PUBLIC_API_URL set to the production domains
- [ ] Only `python -m scripts.seed --catalog` on the live database; first admin created with `scripts.create_admin` (#31, #32)

## Data

- [ ] Migrations applied by the pipeline as a one-off task before the new version; `alembic check` clean (DEV-003: the step and the up/down test exist since #90, #96)
- [ ] RDS automated backups + PITR on; restore drill completed and timed (DB-005, AWS-002)
- [ ] Read-only database role for AI SQL in use (SEC-004: production refuses to start without it since #37; run `scripts.create_readonly_role` on the server)
- [ ] Uploads in S3, private documents not public (AWS-001, SEC-006)

## Payments

- [ ] Paymob sandbox: success, decline, callback HMAC, refund all verified (BE-009) — only when real payments are switched on
- [x] Callback amount/currency check in place (BE-008, #47)
- [ ] Booking expiry and pay-before-check-in rules live (BL-002: built in #50; schedule `python -m scripts.expire_bookings` every ~15 minutes on the server)

## Security

- [ ] Rate limits on auth, AI and write routes; WAF rules on (SEC-005, AWS-003)
- [ ] Security headers on API, uploads and SPA (SEC-009)
- [ ] HTTPS only, HSTS on (AWS-003)
- [ ] Email verification and password reset live (SEC-013: built in #41; needs real SMTP settings on the server)
- [x] Dependency scans (pip-audit, npm audit, image scan) pass in CI (DEV-002, #97)

## Operations

- [ ] Structured logs with request ids in CloudWatch (OBS-001) — *the app writes them (#66); ship to CloudWatch in Phase 8*
- [ ] Error tracking and alarms (5xx, latency, payment failures, refund failures) routed to the team (OBS-002, AWS-008)
- [ ] Readiness health check used by the load balancer (REL-001) — */health/ready exists (#68); point the load balancer at it*
- [ ] Rolling deploy tested with zero failed requests (REL-003, AWS-004) — *graceful stop built and checked in CI (#94)*
- [ ] Background worker running (REL-005) — *`python -m scripts.worker` exists (#70); run it as a service, with SENTRY_DSN set*
- [ ] Rollback runbook written and rehearsed (DEV-003) — *written: docs/operations/DEPLOY.md (#96); rehearse in staging*

## Quality

- [ ] All CI checks green on the release commit (tests, lint, types, build)
- [ ] End-to-end journeys pass in staging (QA-001)
- [ ] Staging load test at expected launch load meets the SLO (QA-004, PERF-005)
- [ ] AI evaluation baseline recorded for the production models (AI-004)

## Legal and privacy

- [ ] Privacy policy, terms and refund policy approved and linked at sign-up, booking and footer (PRIV-001) — *pages and links done (#79); a lawyer must approve the drafts*
- [x] Account deletion and export available (PRIV-002) — *#77*
- [ ] AI providers and sub-processors disclosed; data terms reviewed (PRIV-003)
- [x] Retention rules implemented (PRIV-004) — *#82; the worker must run*

## Sign-off

| Role | Name | Date | Signature |
|---|---|---|---|
| Team lead | | | |
| Backend | | | |
| Frontend | | | |
| AI | | | |
- [ ] Photo sources and licences confirmed in frontend/src/assets/photos/CREDITS.md, or the images replaced (PRIV-006)
- [ ] `python -m scripts.clean_uploads` run once on the server after deploying #81 (PRIV-005)
