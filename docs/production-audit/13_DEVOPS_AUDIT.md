# 13 — DevOps / CI-CD Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main 02f4f1d · these documents change no application code.

Scope: `.github/workflows/ci.yml`, `docker-compose.yml`, requirements, build scripts, migrations workflow.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 3 | 0 | 0 | 4 | 2 | 0 | 2 |

**Category score: 34 / 100.** GitHub Actions runs lint, migrations check, tests and build on every PR. No Dockerfile or production server config (DEV-001), no deploy/scan stages (DEV-002), manual migrations (DEV-003), no environment separation (DEV-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| DEV-001 | No Dockerfile or production build for the API and frontend | High | Yes | Confirmed | Medium | Open |
| DEV-002 | CI has no deployment, image build or security scanning stages | Medium | No | Confirmed | Medium | Open |
| DEV-003 | Migrations are run by hand; no rollback procedure | Medium | No | Confirmed | Small | Open |
| DEV-004 | No environment separation (dev/staging/prod configuration) | Medium | Yes | Confirmed | Small | Open |

## Findings

### DEV-001 — No Dockerfile or production build for the API and frontend

| Field | Value |
|---|---|
| Issue ID | DEV-001 |
| Category | DevOps / CI-CD |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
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

### DEV-002 — CI has no deployment, image build or security scanning stages

| Field | Value |
|---|---|
| Issue ID | DEV-002 |
| Category | DevOps / CI-CD |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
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

### DEV-003 — Migrations are run by hand; no rollback procedure

| Field | Value |
|---|---|
| Issue ID | DEV-003 |
| Category | DevOps / CI-CD |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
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

### DEV-004 — No environment separation (dev/staging/prod configuration)

| Field | Value |
|---|---|
| Issue ID | DEV-004 |
| Category | DevOps / CI-CD |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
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
