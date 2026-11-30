# 21 — Phase 1 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main a4fde09 · these documents change no application code.

## Verdict

The six planned Phase 1 issues are **resolved and verified**, on their own and working together: SEC-001, SEC-002, SEC-010, SEC-003, BE-001 and DB-001. Every backend and frontend check passes on main (a4fde09).

The re-audit found **one regression**: AI-008 (High, release blocker). SEC-002 correctly refuses AI_MOCK=true in production, but the rule-based trip planner and review sentiment only run under AI_MOCK=true, so with production settings trip generation and reviews with comments return 500. It is added to Phase 1, so **Phase 1 is complete once AI-008 is fixed**. It also found one small gap (SEC-017, /docs public in production) and two stale texts in the new code.

Phase 2 has not started.

## Checks on main a4fde09

| Check | Result |
|---|---|
| Backend tests | 211 passed (125 at the baseline); coverage 95% (93% at the baseline) |
| ruff check / ruff format --check | Clean (168 files) |
| alembic upgrade head + alembic check | No new upgrade operations; no migration was needed for Phase 1 |
| pip-audit | No known vulnerabilities |
| Frontend lint, typecheck, unit tests, build | Pass; 16 tests; bundle unchanged at 652.58 kB |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #29–#35 | `test` and `frontend` passed on every PR |

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| SEC-001 | #30 | With ENVIRONMENT=prod: the app refuses to start without complete Paymob settings; POST /payments/{id}/fake-complete returns 404; a booking can only become `paid` through a verified Paymob callback. | Met, with the approved exception: fake payments are allowed in production only with DEMO_MODE=true | tests/test_settings.py and tests/test_bookings.py (left-over fake payment can't be completed after switching); integration run: missing PAYMOB_HMAC_SECRET → refused naming it; live settings: fake-complete → 404; demo settings: book → company confirms → pay (provider fake) → test card → booking `paid`. |
| SEC-002 | #29 | Starting with ENVIRONMENT=prod and any unsafe value exits with a clear error naming the variable. | Met | tests/test_settings.py; integration run on a scratch database: each unsafe value stops startup, three problems listed at once, no value echoed, `alembic upgrade head` with the dev DB password also refused (scripts and migrations go through the same settings). |
| SEC-010 | #31, #32 | Seed exits with an error in prod; first admin can be created without known passwords. | Met | tests/test_seed_admin.py; integration run: live full seed refused, `--catalog` gave 9 cities and 39 places with 0 hotels and 0 companies, create_admin worked and refused a short/dev password, the dev admin login returned 401; demo seed refused without SEED_PASSWORD, with it: 7 sample users, 0 admins, sample logins only with SEED_PASSWORD. |
| SEC-003 | #33 | Without admin token, every /api/v1/ai/* route returns 401/404 in prod configuration. | Met | tests/test_ai_routes.py (401 without login, 403 traveler and company, 200 admin, absent by default); integration run: live and demo settings → /ai/nl2sql and /ai/chat 404 with or without an admin token. |
| BE-001 | #34 | All listed inputs return 422; no 500 in the API log. | Met | tests/test_input_limits.py, including a schema-wide test that fails CI when a request field has no limit; integration run with live settings: 80-character password on register and login, bad language and 41-character phone all 422, no file left on disk, 0 responses with status 500 in the API log. |
| DB-001 | #35 | pytest aborts with a clear message when pointed at a non-test DB. | Met | tests/test_db_guard.py; full suite run with DATABASE_URL exported to the dev database (dev data untouched); integration run: pytest with TEST_DATABASE_URL pointing at a scratch production database refused, its data intact. |

## Working together

Settings passed explicitly to the API, the migrations and the scripts, on scratch databases. "Live" = ENVIRONMENT=prod with Paymob (placeholder keys) and no DEMO_MODE; "Demo" = ENVIRONMENT=prod, DEMO_MODE=true, fake payments.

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
| Live: fake-complete | 404 |
| Live: /docs | 200 (SEC-017) |
| Live: responses with status 500 in the API log | 0 |
| Demo: seed without / with SEED_PASSWORD | Refused / seeded accounts, companies, hotels, offers — then stopped at the sample trip (AI-008) |
| Demo: sample logins with the dev password / SEED_PASSWORD; admin@egyptora.dev | 401 / 200; 401 (no admin seeded) |
| Demo: book → company confirms → pay → test card | Booking `paid`, provider `fake` |
| Demo: /ai/chat without a token | 404 |
| Tests: TEST_DATABASE_URL pointing at the scratch live database | Refused before connecting; its data intact |
| API with AI_MOCK=false, USE_LLM=false: generate a trip, analyse reviews | 500, 500 (AI-008) |

What this shows: the production checks (SEC-002) also guard `alembic` and the scripts; the payment rules (SEC-001) and the demo mode fit the seed rules (SEC-010); AI routes stay unmounted in both modes (SEC-003); input limits hold under production settings with no 500 in the logs (BE-001); and the test guard (DB-001) protects a database configured like production. The one failing interaction is AI-008.

## Regressions and gaps found

1. **AI-008 — production AI settings break trip planning and reviews (High, release blocker).** Not caused by a wrong fix: the planner and sentiment always needed AI_MOCK=true, and SEC-002 now makes that impossible in production. Suggested fix (needs your OK, it changes what AI_MOCK means): use the rule-based planner and sentiment whenever no model answers, and keep AI_MOCK only for fixed sample answers such as the recognizer's. Small effort.
2. **SEC-017 — /docs, /redoc and /openapi.json public in production (Low).** Was scenario SC-020 under SEC-002 but not in its fix list. Placed in Phase 2.
3. **Stale texts in app/core/config.py (no behaviour change):** the comment at line 24 names `check_production` (renamed `check_settings` in #30), and the EXPOSE_AI_ROUTES message says the routes "have no login" (admin-only since #33). Recorded under SEC-002; can be fixed with AI-008.

No other regression found: the previous 125 tests still pass unchanged except the two Paymob tests updated in #30 on purpose (fake-complete now 404 instead of 409 under Paymob; no silent fallback); the frontend needed only regenerated API types.

## Issue details

### SEC-001 — Fake payment provider is the default and the silent fallback

- **Pull request(s):** #30
- **What changed:** `PAYMENT_PROVIDER` is `fake | paymob` and is exactly the provider used: no fallback. `paymob` with any key missing stops startup in every environment, naming the missing keys. In production `fake` is refused unless `DEMO_MODE=true` (the agreed design for a demo site); `DEMO_MODE` with `paymob` is refused. `POST /payments/{id}/fake-complete` returns 404 unless `PAYMENT_PROVIDER=fake`.
- **Verification:** tests/test_settings.py and tests/test_bookings.py (left-over fake payment can't be completed after switching); integration run: missing PAYMOB_HMAC_SECRET → refused naming it; live settings: fake-complete → 404; demo settings: book → company confirms → pay (provider fake) → test card → booking `paid`.
- **Remaining risk:** Acceptance deviation by decision: fake payments are allowed in production with DEMO_MODE=true. Real-money safety still depends on BE-009 (Paymob never run against its sandbox) and BE-008 (callback amount not checked).

### SEC-002 — No production settings validation: default JWT secret, AI mock, exposed AI routes

- **Pull request(s):** #29
- **What changed:** `ENVIRONMENT` is `dev | test | prod`. `get_settings()` runs `check_settings()`: with `prod` it stops startup and lists every problem at once (dev JWT secret or under 32 characters, AI_MOCK, EXPOSE_AI_ROUTES, no or the development DB password, non-https or localhost CORS_ORIGINS / FRONTEND_URL / PUBLIC_API_URL, CORS `*`). A plain `UnsafeSettingsError` names variables only; pydantic's error would have printed values.
- **Verification:** tests/test_settings.py; integration run on a scratch database: each unsafe value stops startup, three problems listed at once, no value echoed, `alembic upgrade head` with the dev DB password also refused (scripts and migrations go through the same settings).
- **Remaining risk:** Found by the re-audit: AI-008 (production AI settings break planning and reviews) and SEC-017 (/docs public). JWT_SECRET strength is checked by length only. Two texts in app/core/config.py are stale: the comment at line 24 names `check_production` (now `check_settings`) and the EXPOSE_AI_ROUTES message says the routes "have no login" (admin-only since #33).

### SEC-010 — Seed script creates an admin with a published password; no safe first-admin bootstrap

- **Pull request(s):** #31, #32
- **What changed:** `scripts/seed.py` decides from the environment: dev/test as before; prod without DEMO_MODE refuses sample data; a demo server needs `SEED_PASSWORD` (12+ characters, not the dev one) and seeds no admin. `--catalog` (#32) seeds only the real reference data (cities, interests, places, search examples, ready-made trips) anywhere. New `scripts/create_admin.py` creates an admin from ADMIN_EMAIL with ADMIN_PASSWORD or a hidden prompt.
- **Verification:** tests/test_seed_admin.py; integration run: live full seed refused, `--catalog` gave 9 cities and 39 places with 0 hotels and 0 companies, create_admin worked and refused a short/dev password, the dev admin login returned 401; demo seed refused without SEED_PASSWORD, with it: 7 sample users, 0 admins, sample logins only with SEED_PASSWORD.
- **Remaining risk:** The demo seed stops at the sample trip under production AI settings (AI-008). No way to reset or disable an admin except the database (SEC-013, no admin user management). On AWS, create_admin needs a one-off task or ECS exec.

### SEC-003 — Internal AI endpoints are public and unauthenticated

- **Pull request(s):** #33
- **What changed:** `EXPOSE_AI_ROUTES` defaults to false; when on, the six /api/v1/ai/* routes need an admin token. Production already refuses `EXPOSE_AI_ROUTES=true` (#29). The app's own features reach the AI through their own routes.
- **Verification:** tests/test_ai_routes.py (401 without login, 403 traveler and company, 200 admin, absent by default); integration run: live and demo settings → /ai/nl2sql and /ai/chat 404 with or without an admin token.
- **Remaining risk:** None found. The AI owners now sign in as admin in Swagger to use these routes.

### BE-001 — Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500

- **Pull request(s):** #34
- **What changed:** New `app/core/limits.py` (passwords at most 72 bytes, Language `en|ar`, Url/ShortText/Text/LongText) used by every request schema and the company sign-up form; list sizes limited; `verify_password` treats over-long input as a miss.
- **Verification:** tests/test_input_limits.py, including a schema-wide test that fails CI when a request field has no limit; integration run with live settings: 80-character password on register and login, bad language and 41-character phone all 422, no file left on disk, 0 responses with status 500 in the API log.
- **Remaining risk:** Query parameters (search boxes) have no length limit; they only filter, no 500 seen. The hotels CSV import bypasses the schemas (TEXT columns, no 500). Website URL validation is still SEC-015. The frontend has no maxLength on inputs; the API's 422 message is shown instead.

### DB-001 — Running the test suite against a non-test database drops all its tables

- **Pull request(s):** #35
- **What changed:** Tests take the database from `TEST_DATABASE_URL` (default local egyptora_test) and overwrite DATABASE_URL and READONLY_DATABASE_URL. The run stops while loading conftest unless the name ends with `_test`, and checks `current_database()` again right before the first DROP. CI passes TEST_DATABASE_URL.
- **Verification:** tests/test_db_guard.py; full suite run with DATABASE_URL exported to the dev database (dev data untouched); integration run: pytest with TEST_DATABASE_URL pointing at a scratch production database refused, its data intact.
- **Remaining risk:** The guard trusts the naming convention: a real database named *_test would not be protected.

## Remaining risks and unverified behaviour

- **Real money:** Paymob has never been run against its sandbox (BE-009); the callback amount is not checked (BE-008). The Phase 1 runs used placeholder Paymob keys and never reached Paymob.
- **AI on servers:** without a model key, scans always answer "not sure" (documented in AI-008). Model behaviour itself is still unverified (no key in this environment).
- **Settings:** JWT_SECRET strength is checked by length only; READONLY_DATABASE_URL is not yet required in production (SEC-004).
- **Admin accounts:** an admin can't be reset or disabled except in the database (SEC-013); on AWS, `create_admin` needs a one-off task or ECS exec (to document with AWS-004).
- **Demo site:** all sample accounts share SEED_PASSWORD, so anyone given it can sign in as any sample company or traveler (expected for a demo).
- **Input limits:** query parameters (search boxes) have no length limit (no 500 seen); the hotels CSV import bypasses the request schemas (TEXT columns, no 500).
- **Test guard:** relies on the `_test` naming convention.
- **Team setup:** teammates who exported DATABASE_URL for tests must use TEST_DATABASE_URL; AI owners now need an admin login in Swagger.

## Changes to the tracking documents

- Status: SEC-001, SEC-002, SEC-003, SEC-010, BE-001, DB-001 → **Resolved** with PR references (16, category files, 18, 20).
- New issues: AI-008 (Phase 1), SEC-017 (Phase 2).
- Notes added to SEC-015 (phone part fixed by #34; website validation still open) and BE-007 (probe path no longer reaches the file save).
- Scenarios: 12 re-tested (SC-002, SC-003, SC-004, SC-010, SC-011, SC-012, SC-020, SC-021, SC-029, SC-030, SC-043, SC-049) and 6 added (SC-064 to SC-069) in 17.
- Scores: Security 28 → 48, Backend 66 → 70, Database 58 → 64, Testing 64 → 70, AI 48 → 42 (AI-008); overall 49 → 51.
- Counts: 95 issues, 6 resolved, 30 open release blockers. Recommendation unchanged: **NOT READY**.

## Next step

Fix AI-008 (and the two stale texts) to close Phase 1, after your OK on the suggested approach. Then Phase 2, starting with SEC-004.
