# 27 — Phase 7 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

## Verdict

**Phase 7 is complete in the app.** Three of its seven issues are resolved and verified: CQ-002, DEV-003 and CQ-001.

The other four are built and checked in CI: DEV-001 (images), REL-003 (server command and graceful stop), DEV-004 (environments) and DEV-002 (scans and publishing). Each one's acceptance criterion needs staging: the image running there, a merge deploying there, settings read from Secrets Manager, a rolling deploy dropping no requests. They close in Phase 8. That includes both Phase 7 release blockers (DEV-001, DEV-004).

Every backend, frontend and CI check passes on main (999da73). The integration run with Phases 1–7 together is clean. The re-audit found four problems, all fixed before the phase ended (below). No regression in Phases 1–6. The overall recommendation is still **NOT READY**: 14 open release blockers, all needing AWS staging, backups or end-to-end tests, plus the OBS-002 drill and the PRIV-003 provider review.

Owner input (2026-12-15): Claude writes the code and reports what was done; the AWS deploy (Phase 8) is done together, step by step, as a course. Docker Desktop works on the owner's laptop.

## Timeline

Merged on 2026-12-15 (UTC).

| Step | PR |
|---|---|
| CQ-002 Python lock files with hashes; Dependabot | #86 |
| DEV-001 images for the API, worker and web app; compose runs the whole app; CI builds and smoke-tests them | #90 |
| REL-003 production server command and graceful stop | #94 |
| DEV-004 dev, test, staging and prod; staging held to the prod checks; settings file check | #95 |
| DEV-003 every migration up and down in CI; release and rollback runbook | #96 |
| DEV-002 dependency audits, image scans and publishing to GHCR in CI | #97 |
| DEV-002 follow-up: retry a refused first push; link the packages to the repository | #98 |
| CQ-001 dead helpers and constants removed | #99 |
| Re-audit, integration run repeated, documents updated | #28 (docs) |

Dependabot opened #87–#89 and #91–#93 (Actions v7, npm minor updates, @types/node 26, TypeScript 7). They are left for review; TypeScript 7 is a major version.

## Checks on main 999da73

| Check | Result |
|---|---|
| Backend tests | 561 passed (555 after Phase 6, +7 new, −1 removed with `not_implemented`); coverage 96%, CI floor 94% |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | Head is 0027 (no new migrations); every revision up, down and up again (tests/test_migrations.py) |
| pip-audit --strict (lock) | No known vulnerabilities |
| Frontend lint, typecheck, unit tests, build | Pass; 21 tests; JS chunk 699.28 kB |
| npm audit (production, high and up) | 0 vulnerabilities |
| CI images job | Builds and starts the stack, migrations exit 0, ready behind nginx, deep link served, uid 10001, clean SIGTERM, Trivy clean for fixable HIGH/CRITICAL |
| Publish on push to main | Both images on GHCR, tagged with the commit and `main` |

No new migrations. On a development machine: `pip install -r requirements-dev.txt` (now a lock file). To run the whole app from the images: `docker compose --profile app up --build`, then once `docker compose --profile app run --rm migrate python -m scripts.seed`, and open http://localhost:8080.

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| CQ-002 | #86 | Builds reproducible from lock file. | Met | CI and the API image install from the locks with `--require-hashes`; pip-audit on the lock clean; Dependabot PRs opened. |
| DEV-001 | #90 | Image builds in CI and runs migrations + server in staging. | Partly: builds, migrates and serves in CI; staging in Phase 8 | CI images job on every PR since #90; published from main. |
| REL-003 | #94 | Rolling deploy drops no requests. | Partly: graceful stop verified; rolling deploy in Phase 8 | By hand: request in flight finishes after SIGTERM, new ones refused. CI: API and worker exit 0. Integration run: exit 0, both worker processes finish. |
| DEV-004 | #95 | Staging and prod run with validated, separate settings. | Partly: environments and checks done; staging/prod settings from Secrets Manager in Phase 8 | tests/test_environments.py; integration run (below). |
| DEV-003 | #96 (and #90) | Pipeline runs migrations; downgrade tested. | Met | tests/test_migrations.py in CI; the migrate step exits 0 in the CI images job; docs/operations/DEPLOY.md. |
| DEV-002 | #97, #98 | Merges to main deploy to staging automatically. | Partly: build, scan and publish done; the deploy job comes with staging | All jobs green on #97–#99; push run published both images. |
| CQ-001 | #99 | No unused settings/helpers. | Met | Every setting used; vulture's remaining reports are names used by FastAPI, SQLAlchemy and Sentry; suite passes. |

## Working together

The integration run from Phases 1–6, repeated with Phase 7 checks. Production settings, both servers on 2 workers, scratch databases migrated from empty.

| Check | Result |
|---|---|
| `check_settings` on staging.env.example / prod.env.example | exit 1 / exit 1, 8 placeholders named in each |
| `check_settings` on a file with the live-site values | exit 0, ENVIRONMENT=prod |
| ENVIRONMENT=staging with a short JWT secret | refused (1 problem) |
| ENVIRONMENT=qa | refused: must be dev, test, staging or prod |
| Live database revision | head |
| The image's server command: /health/ready | 200 |
| SIGTERM: exit code, worker processes finished | 0, 2 |
| `not_implemented` left in app/ | 0 |

Every Phase 1–6 check gave the same result as in the Phase 6 run, apart from timings and dates. One line differs: after the account deletion, sign-in now answers 401 where the Phase 6 run hit the sign-in rate limit (429) — the same refusal, depending on how many wrong-password checks fell in the current window.

## Regressions and gaps found during Phase 7

1. **Fixable HIGH CVEs in the base image (fixed in #97).** The first Trivy scan found nine in the Debian packages of python:3.12-slim (glibc privilege escalation, two OpenSSL QUIC denial-of-service issues, zstd). The API image now applies Debian security updates, and the web image Alpine's.
2. **A hijacked GitHub Action (avoided in #97).** trivy-action tags 0.0.1–0.34.2 were taken over in March 2026 (GHSA-69fq-xp46-6x23); the version first written doesn't exist any more. The workflow uses v0.36.0, an immutable release.
3. **GHCR refused a new package's first push once (fixed in #98).** The API image published, the web image's manifest was denied; re-running the job published it. The publish step now retries, and both images are labelled with the repository.
4. **The integration script left servers running (fixed in the script).** It killed the wrapper shell, not the server, so servers outlived each run. A later run could have reached a stale server on the same port; the Phase 7 check first did. The script now starts each server so that its PID is the server's. The Phase 6 run showed Phase 6 behaviour (consents, the AI switch), which an older server couldn't have, so its results stand.
5. **Found and fixed inside the PRs:**
   - The stairway test turned off the app's loggers through Alembic's `fileConfig` (#96).
   - A `<from Secrets Manager>` placeholder passed the JWT length check, so placeholders are refused (#95).
   - The settings test inherited the test environment (#95).

## Remaining risks and owner tasks before launch

- **Phase 8 closes the four "partly" items:** the ECS service running the image with a migrate task, a deploy job from main through GitHub OIDC, settings from Secrets Manager, and a rolling deploy with no failed requests. Rehearse the rollback runbook in staging.
- **Dependabot PRs** need a human review each week; hold back major versions (TypeScript 7) until tested.
- **GHCR packages** are private by default. ECS will pull them from ECR in Phase 8, or GHCR with a token.
- **The web image** uses nginx 1.27 with Alpine updates on top; move to the current stable nginx tag when convenient.

## Issue details

### CQ-002 — Dependencies are unpinned

- **Pull request(s):** #86
- **What changed:** requirements.in and requirements-dev.in hold the allowed ranges. requirements.txt and requirements-dev.txt are uv-compiled lock files with exact versions and hashes for Python 3.11+. Dependabot: pip and npm weekly, GitHub Actions monthly. README: how to change a dependency.
- **Verification:** CI and the image install from the locks with hashes; pip-audit --strict on the lock clean.
- **Remaining risk:** Update PRs need review.

### DEV-001 — No Dockerfile or production build for the API and frontend

- **Pull request(s):** #90
- **What changed:** One API image (also the worker and the migration step): python:3.12-slim, two stages, hashed install, OS security updates, uid 10001, no secrets, HEALTHCHECK. Web image: Vite build served by nginx-unprivileged on 8080, proxying /api, /uploads and /health to the API, SPA fallback, long cache for hashed assets. Allow-list .dockerignore files. Compose profile `app`: db → migrate → api + worker → web.
- **Verification:** CI images job on every PR (migrations exit 0, ready through nginx, index and a deep link, request id header, worker running, uid 10001).
- **Why still open:** the image must run migrations and the server in staging (Phase 8).

### REL-003 — No graceful shutdown/production server configuration

- **Pull request(s):** #94
- **What changed:** `exec uvicorn --workers $WEB_CONCURRENCY --timeout-graceful-shutdown $GRACEFUL_TIMEOUT --timeout-keep-alive 75 --proxy-headers` (defaults 2 workers, 25 s); STOPSIGNAL SIGTERM; compose gives 30 s; FORWARDED_ALLOW_IPS limits whose X-Forwarded-For is trusted.
- **Verification:** by hand, an 8 s request answered 200 after SIGTERM at 2 s and a new request was refused; CI and the integration run exit 0 on SIGTERM.
- **Why still open:** a rolling deploy in staging must drop no requests (Phase 8, AWS-004).

### DEV-004 — No environment separation (dev/staging/prod configuration)

- **Pull request(s):** #95
- **What changed:** ENVIRONMENT is one of dev, test, staging, prod. Staging gets the production checks. Placeholders from the examples are refused. deploy/env/ documents every variable per environment and its source. `python -m scripts.check_settings <file>` exits 1 if the app would refuse the file.
- **Verification:** tests/test_environments.py; integration run as above.
- **Why still open:** staging and prod must run with their own settings from Secrets Manager (Phase 8, AWS-005).

### DEV-003 — Migrations are run by hand; no rollback procedure

- **Pull request(s):** #96 (and #90)
- **What changed:** Stairway test of every revision on a scratch database; migrations run as a one-off step before the new version (compose and CI now, the ECS task in Phase 8); docs/operations/DEPLOY.md with the release order, expand/contract and rollback.
- **Verification:** tests/test_migrations.py in CI; the migrate step in the images job; the live scratch database at head.
- **Remaining risk:** Rehearse the rollback in staging.

### DEV-002 — CI has no deployment, image build or security scanning stages

- **Pull request(s):** #97, #98
- **What changed:** Read-only token by default; coverage floor 94%; `security` job (pip-audit, npm audit); Trivy scans of both images (fixable HIGH/CRITICAL fail); publishing to GHCR on pushes to main, with retries.
- **Verification:** all jobs green on #97–#99; both images published from main.
- **Why still open:** a merge to main must deploy to staging; the deploy job is added with the staging infrastructure (Phase 8).

### CQ-001 — `environment` setting and other dead configuration

- **Pull request(s):** #99 (and #95)
- **What changed:** `environment` drives the per-environment checks. Removed `not_implemented()` and four unused constants; one privacy contact address instead of two.
- **Verification:** vulture; full suite passes.
- **Remaining risk:** None found.
