# 13 — DevOps / CI-CD Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: `.github/workflows/ci.yml`, `docker-compose.yml`, requirements, build scripts, migrations workflow.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 3 | 0 | 0 | 4 | 2 | 1 | 2 |

**Category score after Phase 7: 72 / 100** (baseline 34). Locked, hash-checked dependencies with Dependabot (CQ-002); API, worker and web images that CI builds, migrates, smoke-tests, stops with SIGTERM, scans and publishes to GHCR from main (DEV-001, DEV-002); every migration upgraded and downgraded in CI, with a release and rollback runbook (DEV-003); named environments with a settings check per file (DEV-004). Loses points until a merge to main deploys to staging and the images run there (Phase 8).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| DEV-001 | No Dockerfile or production build for the API and frontend | High | Yes | Confirmed | Medium | Open (image built, migrated and smoke-tested in CI in #90; staging run in Phase 8) |
| DEV-002 | CI has no deployment, image build or security scanning stages | Medium | No | Confirmed | Medium | Open (build, scan and publish in #97, #98; staging deploy in Phase 8) |
| DEV-003 | Migrations are run by hand; no rollback procedure | Medium | No | Confirmed | Small | Resolved (#90, #96) |
| DEV-004 | No environment separation (dev/staging/prod configuration) | Medium | Yes | Confirmed | Small | Open (environments and settings checks in #95; staging and prod settings from Secrets Manager in Phase 8) |

## Findings

### DEV-001 — No Dockerfile or production build for the API and frontend

| Field | Value |
|---|---|
| Issue ID | DEV-001 |
| Category | DevOps / CI-CD |
| Severity | High |
| Release blocker | Yes |
| Status | Open (image built, migrated and smoke-tested in CI in #90; staging run in Phase 8) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | CQ-002 |
| Remediation phase | 7 |

- **Location:** Repository root (only docker-compose.yml for a dev database)
- **Current behavior:** There is no container image definition, no production start command, no static build hosting plan.
- **Expected behavior:** Multi-stage Dockerfile for the API (non-root user, pinned deps), frontend build artefact published to S3/CloudFront.
- **Evidence:** File inventory (19_AUDIT_COVERAGE.md).
- **Reproduction steps:** N/A
- **Root cause:** Not deployed yet.
- **Impact:** Cannot deploy to ECS/App Runner.
- **Recommended fix:** Add Dockerfile + .dockerignore; document build and run.
- **Acceptance criteria:** Image builds in CI and runs migrations + server in staging.
- **Verification method:** CI build job.

#### Phase 7 progress (2026-12-15, main 999da73) — still open

- **Pull request(s):** #90 (and #94, #97)
- **What changed:** `Dockerfile`: one image for the API, the job worker and migrations. Two stages on python:3.12-slim, dependencies installed from the hashed lock (`--require-hashes`, CQ-002), Debian security updates applied, user uid 10001, no secrets inside, HEALTHCHECK on /health. `frontend/Dockerfile`: Vite build, then nginx-unprivileged on port 8080 serving the SPA (deep links fall back to index.html, hashed assets cached a year) and passing /api, /uploads and /health to the API, so the browser sees one origin as in development. `.dockerignore` files are allow-lists. `docker-compose.yml` profile `app`: db → migrate (runs `alembic upgrade head` once and exits) → api + worker → web on http://localhost:8080.
- **Verification:** the CI `images` job on every PR: compose builds and starts everything, waits for /health/ready through nginx, then checks the migrate exit code 0, the SPA index and a deep link, the X-Request-ID header, the worker start line and uid 10001. Passed on #90 and every later PR.
- **Why still open:** the acceptance criterion is the image running migrations and the server in staging: Phase 8 (AWS-004).

### DEV-002 — CI has no deployment, image build or security scanning stages

| Field | Value |
|---|---|
| Issue ID | DEV-002 |
| Category | DevOps / CI-CD |
| Severity | Medium |
| Release blocker | No |
| Status | Open (build, scan and publish in #97, #98; staging deploy in Phase 8) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | DEV-001 |
| Remediation phase | 7 |

- **Location:** .github/workflows/ci.yml
- **Current behavior:** CI runs lint, migrations check, tests and the frontend build. It does not build images, scan dependencies/images, or deploy to staging.
- **Expected behavior:** Pipeline: test → build image → scan (pip-audit, npm audit, image scan) → deploy to staging → smoke test → manual promote.
- **Evidence:** Workflow content.
- **Reproduction steps:** N/A
- **Root cause:** Not needed until deployment.
- **Impact:** Manual, error-prone releases.
- **Recommended fix:** Extend the workflow; use GitHub OIDC to assume an AWS deploy role.
- **Acceptance criteria:** Merges to main deploy to staging automatically.
- **Verification method:** Pipeline run.

#### Phase 7 progress (2026-12-15, main 999da73) — still open

- **Pull request(s):** #97, #98
- **What changed:** `.github/workflows/ci.yml`: read-only token by default; `test` adds a coverage floor of 94%; a new `security` job (pip-audit --strict on the lock, npm audit for high and critical); the `images` job scans both images with Trivy (fixable HIGH/CRITICAL fail the build) and, on pushes to main only, publishes `ghcr.io/hamdyelbauomi/egyptora-{api,web}` tagged with the commit and `main`. The Trivy action is pinned to v0.36.0, an immutable release: its older tags were hijacked in March 2026 (GHSA-69fq-xp46-6x23). The first scan found nine fixable HIGH CVEs in the Debian base (glibc, OpenSSL, zstd); the images now apply OS security updates. A package's first push to GHCR was refused once; the publish step retries (#98).
- **Verification:** all four jobs green on #97, #98 and #99; the push run on main published both images (digests in the job log).
- **Why still open:** the acceptance criterion is that a merge to main deploys to staging. The deploy job (GitHub OIDC → AWS role → migrate task → new service version → smoke test) is added with the staging infrastructure in Phase 8.

### DEV-003 — Migrations are run by hand; no rollback procedure

| Field | Value |
|---|---|
| Issue ID | DEV-003 |
| Category | DevOps / CI-CD |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#90, #96) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | DEV-002 |
| Remediation phase | 7 |

- **Location:** README.md (manual `alembic upgrade head`); migrations/versions/*
- **Current behavior:** No defined step for running migrations during deploy, and no tested downgrade/rollback plan (downgrades exist but are not tested in CI).
- **Expected behavior:** Migrations run as a one-off task before the new version starts; backward-compatible migration policy; rollback runbook.
- **Evidence:** CI runs `alembic upgrade head && alembic check` only.
- **Reproduction steps:** N/A
- **Root cause:** Manual workflow.
- **Impact:** Failed deploys leave schema and code out of sync.
- **Recommended fix:** Add a migration task in the deploy pipeline; test downgrade in CI.
- **Acceptance criteria:** Pipeline runs migrations; downgrade tested.
- **Verification method:** CI step.

#### Resolution (Phase 7, verified 2026-12-15 on main 999da73)

- **Pull request(s):** #96 (and #90)
- **What changed:** tests/test_migrations.py runs a stairway test on a scratch database: every revision goes up, down and up again, and `downgrade base` leaves only alembic_version (no tables, types or functions). Migrations run as their own one-off step before the new API starts: the `migrate` service in compose and in the CI images job (#90), and the same command for the deploy task in Phase 8. docs/operations/DEPLOY.md: release order, the expand/contract rule for changes the running version can't read, and the rollback steps (roll the service back; downgrade only with a tested downgrade and a backup).
- **Verification:** tests/test_migrations.py in CI (about 5 s); the migrate step exits 0 in the CI images job. Integration run: the live scratch database reports the head revision.
- **Remaining risk:** The rollback runbook is rehearsed in staging (release checklist).

### DEV-004 — No environment separation (dev/staging/prod configuration)

| Field | Value |
|---|---|
| Issue ID | DEV-004 |
| Category | DevOps / CI-CD |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open (environments and settings checks in #95; staging and prod settings from Secrets Manager in Phase 8) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 7 |

- **Location:** app/core/config.py; .env.example
- **Current behavior:** One settings class with dev defaults; no staging/prod variable sets or documented required variables per environment.
- **Expected behavior:** Per-environment configuration sourced from Secrets Manager/SSM, validated at startup.
- **Evidence:** SEC-002 evidence.
- **Reproduction steps:** N/A
- **Root cause:** Single environment so far.
- **Impact:** Prod running with dev settings.
- **Recommended fix:** Document variables per environment; load from AWS (AWS-005).
- **Acceptance criteria:** Staging and prod run with validated, separate settings.
- **Verification method:** Startup validation tests.

#### Phase 7 progress (2026-12-15, main 999da73) — still open

- **Pull request(s):** #95
- **What changed:** ENVIRONMENT accepts only dev, test, staging or prod. Staging gets the same startup checks as prod (`Settings.deployed`): no development secrets, no fake payments without DEMO_MODE, API docs hidden, JSON logs, real email. A value still holding a `<...>` placeholder from the examples is refused. deploy/env/ has a README and staging/prod examples listing every variable and where each comes from (Secrets Manager or plain configuration); real files are gitignored. `python -m scripts.check_settings <file>` runs the startup checks on a settings file and exits 1 if the app would refuse it.
- **Verification:** tests/test_environments.py (unknown names refused, staging held to the prod checks, placeholders refused, the examples fail the check and a complete file passes). Integration run: both examples exit 1 with 8 placeholders listed; the live-site settings pass; staging with a short JWT secret and ENVIRONMENT=qa are refused.
- **Why still open:** the acceptance criterion is staging and prod running with separate validated settings, read from Secrets Manager (AWS-005): Phase 8.
