# 19 — Audit Coverage

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

## Environment

- Audit container: Linux, 2 vCPU, Python 3.13.18, Node 22.23.5, PostgreSQL 16.15 (local, port 5433), Chromium via Playwright.
- Code: branch `main` at a3ab873 (main). Audit documents on branch `docs/production-audit`.
- Installed backend versions: FastAPI 0.165.0, Starlette 1.7.0, SQLAlchemy 2.1.9, PyJWT 2.15.0, bcrypt 5.0.0, python-multipart 0.0.32.
- No model API key, no SMTP, no Paymob keys and no AWS access were used. Nothing was deployed. No production system was contacted.

## Commands run and results

| Check | Command | Result |
|---|---|---|
| Backend tests + coverage | `pytest --cov=app` | 125 passed; 93% coverage (5,295 statements, 394 missed) |
| Backend lint | `ruff check .` | All checks passed |
| Backend format | `ruff format --check .` | 161 files already formatted |
| Python dependencies | `pip-audit -r requirements.txt` | No known vulnerabilities |
| Frontend type check | `npm run typecheck` | Passed |
| Frontend lint | `npm run lint` (oxlint --deny-warnings) | Passed |
| Frontend tests | `npm test` (vitest) | 7 files, 16 tests passed |
| Frontend build | `npm run build` | Passed; one JS chunk 652.58 kB (178.91 kB gzip), size warning |
| npm dependencies | `npm audit --omit=dev` and `npm audit` | 0 vulnerabilities |
| Accessibility | axe-core 4.10.2 via Playwright, tags wcag2a + wcag2aa | Only colour-contrast violations: / 15, /sign-in 4, /plan/interests 4, /trips/1 7, /hotels 2, /bookings 2 |
| Query counts | SQLAlchemy `before_cursor_execute` counter around TestClient calls | See 07_PERFORMANCE_AUDIT.md |
| Throughput | httpx AsyncClient script, fixed concurrency, against uvicorn (1 worker) | See 07_PERFORMANCE_AUDIT.md |
| Unindexed FKs | `pg_constraint` (contype = 'f') left-joined to `pg_index` on the leading column | 18 columns, listed in DB-002 |
| CHECK constraints | `pg_constraint` where contype = 'c' | 1 (reviews.rating) |
| Live probes | curl / httpx against the local API (oversized input, wrong passwords, unauthenticated AI routes, headers, /docs) | See 17_SCENARIO_TEST_MATRIX.md |
| SQL guard | `check_sql` and `run_readonly` called directly with bypass strings on the local dev DB, read-only SELECTs only | Bypass confirmed (SEC-004) |

Unindexed foreign-key query used:

```sql
SELECT c.conrelid::regclass AS table_name, a.attname AS column_name
FROM pg_constraint c
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
LEFT JOIN pg_index i ON i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1]
WHERE c.contype = 'f' AND i.indexrelid IS NULL
ORDER BY 1, 2;
```

## Code inspected

| Area | Files | Depth |
|---|---|---|
| Core | app/core/config.py, database.py, security.py, deps.py, storage.py, mailer.py, app/main.py | Line by line |
| Accounts & auth | app/modules/accounts/* | Line by line |
| Companies, reviews, trust | app/modules/companies/* | Line by line |
| Offers, hotels | app/modules/offers/*, app/modules/hotels/* | Routers and services |
| Trips, totals, sharing, chat | app/modules/trips/*, sharing/*, chat/* | Services and routers |
| Bookings, payments | app/modules/bookings/*, app/modules/payments/* | Line by line |
| Landing, admin stats | app/modules/landing/*, app/modules/admin_stats/* | Services and query counts |
| AI | app/ai/*.py, app/ai/rag/*, app/modules/ai_quality/* | Line by line for llm, recognizer, nl2sql, rag, ai_quality |
| Migrations | migrations/versions/0001–0006 | Constraints and indexes, plus live schema queries |
| Seeds & scripts | scripts/*.py, app/modules/*/seed.py | Guards and credentials |
| Tests | tests/* (27 files), conftest.py | Structure, isolation, gaps |
| Frontend | frontend/src (auth, api client, routes, features for every role), index.html, vite config | Security-relevant code line by line; screens via browser |
| CI & repo | .github/workflows/ci.yml, docker-compose.yml, requirements*.txt, package.json, .env.example, .gitignore | Complete |

## Not covered or not verifiable

| Area | Reason | Related |
|---|---|---|
| Paymob sandbox payments, callbacks, refunds | No sandbox credentials | BE-009 |
| Real model quality, latency, quotas | No model key in the audit container | AI-001, AI-004 |
| Email delivery | No SMTP server | AWS-006 |
| Concurrency races | Not reproduced (timing-dependent); code analysis only | BE-003, BE-006 |
| Load at 100+ concurrent users | Needs staging hardware; estimates only | PERF-005 |
| AWS behaviour | Nothing deployed by instruction | AWS-* |
| Screen readers, keyboard-only, non-Chromium browsers, real phones | Not available | FE-001 |
| Legal compliance and image licences | Needs legal review | PRIV-001, PRIV-006 |
| Penetration testing beyond safe local probes | Out of scope by instruction | — |

## Phase 1 re-audit (2026-11-30, main 02f4f1d)

| Check | Command | Result |
|---|---|---|
| Backend tests + coverage | `pytest --cov=app` | 217 passed; 95% coverage (5,390 statements, 273 missed) |
| Backend lint and format | `ruff check .`, `ruff format --check .` | Clean; 168 files formatted |
| Migrations | `alembic upgrade head && alembic check` | No new upgrade operations |
| Python dependencies | `pip-audit -r requirements.txt` | No known vulnerabilities |
| Frontend | `npm run lint`, `typecheck`, `test`, `build` | All pass; 7 files / 16 tests; JS chunk 652.58 kB (unchanged) |
| npm dependencies | `npm audit --omit=dev`, `npm audit` | 0 vulnerabilities |
| CI | GitHub Actions on PRs #29–#36 | `test` and `frontend` passed on every PR |
| Phase 1 code review | `git diff a3ab873 main` | Findings in 21_PHASE1_COMPLETION_REPORT.md |

Integration run (repeated after #36): two scratch databases owned by a scratch role with a random password, settings passed explicitly (no `.env`), uvicorn on local ports; everything dropped afterwards.

| Check (scratch databases, production settings, local only) | Result |
|---|---|
| Live: one Paymob key missing | Startup refused, names PAYMOB_HMAC_SECRET |
| Live: fake payments without DEMO_MODE | Startup refused |
| Demo: DEMO_MODE together with Paymob | Startup refused |
| Live: EXPOSE_AI_ROUTES + AI_MOCK + short JWT secret | 3 problems listed at once; the secret value not printed |
| Live: `alembic upgrade head` with the development DB password | Refused by the same check |
| Live: full seed | Refused, points to `--catalog` and `create_admin` |
| Live: `seed --catalog` | 9 cities, 39 places, 0 hotels, 0 companies |
| Live: `create_admin` | Created; refused the development password |
| Live: admin signs in with the chosen password / dev admin login | 200 / 401 |
| Live: /ai/nl2sql without and with an admin token | 404 / 404 (not mounted) |
| Live: 80-character password (register, login), bad language, 41-character phone | 422, 422, 422, 422; no orphan file |
| Live: traveler generates a trip (AI_MOCK=false, no model) | 201 |
| Live: scan a photo that AI_MOCK would call Karnak | `not_sure`, no place |
| Live: fake-complete | 404 |
| Live: /docs | 200 (SEC-017, open) |
| Demo: seed without / with SEED_PASSWORD | Refused / all 8 steps: 7 sample users, 0 admins, 4 companies, 70 offers, sample trip shared |
| Demo: sample logins with the dev password / SEED_PASSWORD; admin@egyptora.dev | 401 / 200; 401 (no admin seeded) |
| Demo: book → company confirms → pay → test card | Booking `paid`, provider `fake` |
| Demo: /ai/chat without a token | 404 |
| Demo: traveler generates a trip; review with a complaint; admin analyses reviews; scan | 201; 201 (negative); 200 (positive, negative; "late pickup or delays"); `not_sure` |
| Responses with status 500 in the live and demo API logs | 0 and 0 |
| Fallback log lines | e.g. "trip planner answered by the rule-based planner (no model planner yet) cities=1 days=3 offers=3 places=6"; the review text and the guest name appear in no log |
| Tests: TEST_DATABASE_URL pointing at the scratch live database | Refused before connecting; its data intact |

## Phase 4 re-audit (2026-12-13, main 93856ce)

| Area | Command or method | Result |
|---|---|---|
| Backend tests | `pytest --cov=app` | 479 passed; coverage 96% |
| Lint and format | `ruff check .`, `ruff format --check .` | Clean |
| Migrations | `alembic upgrade head && alembic check`; empty database → head in the integration run | No new upgrade operations; head is 0018 |
| Python dependencies | `pip-audit -r requirements.txt`, `-r requirements-dev.txt` | No known vulnerabilities |
| Frontend | `npm run lint`, `typecheck`, `test`, `build` | All pass; 21 tests; JS chunk 669.98 kB |
| npm dependencies | `npm audit --omit=dev`, `npm audit` | 0 vulnerabilities |
| CI | GitHub Actions on PRs #55–#65 | `test` and `frontend` passed on every PR |
| Slow-model load runs | A local fake OpenAI-compatible model that answers in 8 s; 40 place questions or 5 scans at once on 1 worker; GET /cities or /health timed meanwhile | Before/after numbers in 24_PHASE4_COMPLETION_REPORT.md |
| Throughput | `python -m scripts.load_test`, 20 clients, 8 s per endpoint, 1 worker | /landing 117 → ~1,000 req/s; sign-in 8.4 req/s |
| Query counts | SQLAlchemy cursor-execute counter in tests/test_query_counts.py | Fixed per endpoint |

The integration run was repeated with the Phase 4 checks added (both servers on 2 workers). One check differed from Phase 3, "tampered scan link 200": the script replaced the signature's first character with "0", which changes nothing when it already is "0" (1 time in 16). The script now always changes it; the rerun gave 403, as in Phases 2–3.

## Phase 3 re-audit (2026-12-12, main 602bfde)

| Area | Command or method | Result |
|---|---|---|
| Backend tests | `pytest --cov=app` | 399 passed; coverage 96% |
| Lint and format | `ruff check .`, `ruff format --check .` | Clean |
| Migrations | `alembic upgrade head && alembic check`; an empty database → head; downgrade/upgrade of each new migration | No new upgrade operations; head is 0015 |
| Python dependencies | `pip-audit -r requirements.txt`, `-r requirements-dev.txt` | No known vulnerabilities |
| Frontend | `npm run lint`, `typecheck`, `test`, `build` | All pass; 21 tests; JS chunk 666.86 kB |
| npm dependencies | `npm audit --omit=dev`, `npm audit` | 0 vulnerabilities |
| CI | GitHub Actions on PRs #46–#54 | `test` and `frontend` passed on every merged commit; #51 first failed on migration 0011 from an empty database, fixed in the same PR |
| Paymob documentation | developers.paymob.com (HMAC, callbacks, FAQ), docs.paymob.com and docs.oman.paymob.com (refund, HMAC sample) | Adapter matches; two differences fixed in #47 |
| Browser | Local stack (Playwright, Chrome) | Deadlines in Egypt time, company and admin cancel dialogs, refunds panel, per-person and group cost, price-change notice |
| Races | Two database sessions per test; 5 parallel HTTP requests against 2 workers | One booking, one payment; with the locks removed the tests fail |

The integration run was repeated with the Phase 3 checks added; the demo server now runs with 2 workers too. Results are in 23_PHASE3_COMPLETION_REPORT.md.

## Phase 2 re-audit (2026-12-12, main 262f7fa)

| Area | Command or method | Result |
|---|---|---|
| Backend tests | `pytest --cov=app` | 332 passed; coverage 95% |
| Lint and format | `ruff check .`, `ruff format --check .` | Clean |
| Migrations | `alembic upgrade head && alembic check` | No new upgrade operations (0010 `user_sessions` is the head) |
| Python dependencies | `pip-audit -r requirements.txt`, `-r requirements-dev.txt` | No known vulnerabilities (a plain `pip-audit` lists packages of the audit machine itself, not of the project) |
| Frontend | `npm run lint`, `typecheck`, `test`, `build` | All pass; 19 tests; JS chunk 659.67 kB |
| npm dependencies | `npm audit --omit=dev`, `npm audit` | 0 vulnerabilities |
| CI | GitHub Actions on PRs #37–#45 | `test` and `frontend` passed on every PR |
| Phase 2 code review | `git diff 02f4f1d 262f7fa` | Findings in 22_PHASE2_COMPLETION_REPORT.md |
| Browser | Two tabs on the local stack (Playwright, Chrome) | Second tab signed in from the first; "Sign out on all devices" signed out both; old refresh token 401 |
| Timing | Live API against a mail server that waits 2 s | Forgot-password 0.018 s (account) / 0.004 s (none); sign-in ~0.24 s either way |

The Phase 1 integration run was repeated with the Phase 2 checks added (same method: scratch role and databases, settings passed explicitly, live server with 2 workers, everything dropped afterwards). Results are in 22_PHASE2_COMPLETION_REPORT.md.

## Safety notes

- No application source file was modified. The only additions are the files in `docs/production-audit/`.
- Destructive checks (DB-001) were confirmed by reading the code only.
- The SQL-guard check ran SELECT statements on the local development database only; no data was changed. Results are described, not reproduced, in this report; no hashes or personal data are included.
- No secrets appear in these documents.
- The Phase 4 re-audit changed no application code (fixes in PRs #55–#65). The load runs used local servers on separate ports and a local fake model; the dev database got a few usage rows for a screenshot, removed afterwards.
- The Phase 3 re-audit changed no application code (the fixes are in PRs #46–#54). Its integration run used scratch databases and roles, dropped afterwards. Browser checks that needed a particular state changed one dev row briefly and put it back.
- The Phase 2 re-audit changed no application code (the fixes are in PRs #37–#45). Its integration run used scratch databases and roles, dropped afterwards, with throwaway secrets that were never written down.
- The Phase 1 re-audit changed no application code. Its integration run used scratch databases and a scratch role (dropped afterwards) and generated throwaway secrets that were never written down.
