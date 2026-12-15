# 21 — Phase 1 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main 02f4f1d · these documents change no application code.

## Verdict

**Phase 1 is complete.** Its six planned issues (SEC-001, SEC-002, SEC-010, SEC-003, BE-001, DB-001) and AI-008, the regression the Phase 1 re-audit found, are resolved and verified, on their own and working together. Every backend and frontend check passes on main (02f4f1d).

One small gap stays open for Phase 2: SEC-017 (/docs public in production, Low). The overall recommendation is still **NOT READY** (29 open release blockers in later phases).

Phase 2 has not started.

## Timeline

| Date | Step | PR |
|---|---|---|
| 2026-11-30 | SEC-002 production settings check | #29 |
| 2026-11-30 | SEC-001 no silent fake payments; DEMO_MODE | #30 |
| 2026-11-30 | SEC-010 seed rules and create_admin | #31 |
| 2026-11-30 | Seed `--catalog` (follow-up to SEC-010) | #32 |
| 2026-11-30 | SEC-003 AI test routes off by default, admin-only | #33 |
| 2026-11-30 | BE-001 input limits | #34 |
| 2026-11-30 | DB-001 test database guard | #35 |
| 2026-11-30 | Re-audit: AI-008 and SEC-017 found | #28 (docs) |
| 2026-11-30 | AI-008 rule-based planner and sentiment without AI_MOCK; stale config texts | #36 |
| 2026-11-30 | Integration run repeated, documents updated | #28 (docs) |

## Checks on main 02f4f1d

| Check | Result |
|---|---|
| Backend tests | 217 passed (125 at the baseline); coverage 95% (93% at the baseline) |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | No new upgrade operations; no migration was needed for Phase 1 |
| pip-audit | No known vulnerabilities |
| Frontend lint, typecheck, unit tests, build | Pass; 16 tests; bundle unchanged at 652.58 kB |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #29–#36 | `test` and `frontend` passed on every PR |

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| SEC-001 | #30 | With ENVIRONMENT=prod: the app refuses to start without complete Paymob settings; POST /payments/{id}/fake-complete returns 404; a booking can only become `paid` through a verified Paymob callback. | Met, with the approved exception: fake payments are allowed in production only with DEMO_MODE=true | tests/test_settings.py and tests/test_bookings.py (left-over fake payment can't be completed after switching); integration run: missing PAYMOB_HMAC_SECRET → refused naming it; live settings: fake-complete → 404; demo settings: book → company confirms → pay (provider fake) → test card → booking `paid`. |
| SEC-002 | #29 | Starting with ENVIRONMENT=prod and any unsafe value exits with a clear error naming the variable. | Met | tests/test_settings.py; integration run on a scratch database: each unsafe value stops startup, three problems listed at once, no value echoed, `alembic upgrade head` with the dev DB password also refused (scripts and migrations go through the same settings). |
| SEC-010 | #31, #32 | Seed exits with an error in prod; first admin can be created without known passwords. | Met | tests/test_seed_admin.py; integration run: live full seed refused, `--catalog` gave 9 cities and 39 places with 0 hotels and 0 companies, create_admin worked and refused a short/dev password, the dev admin login returned 401; demo seed refused without SEED_PASSWORD, with it: 7 sample users, 0 admins, sample logins only with SEED_PASSWORD. |
| SEC-003 | #33 | Without admin token, every /api/v1/ai/* route returns 401/404 in prod configuration. | Met | tests/test_ai_routes.py (401 without login, 403 traveler and company, 200 admin, absent by default); integration run: live and demo settings → /ai/nl2sql and /ai/chat 404 with or without an admin token. |
| BE-001 | #34 | All listed inputs return 422; no 500 in the API log. | Met | tests/test_input_limits.py, including a schema-wide test that fails CI when a request field has no limit; integration run with live settings: 80-character password on register and login, bad language and 41-character phone all 422, no file left on disk, 0 responses with status 500 in the API log. |
| DB-001 | #35 | pytest aborts with a clear message when pointed at a non-test DB. | Met | tests/test_db_guard.py; full suite run with DATABASE_URL exported to the dev database (dev data untouched); integration run: pytest with TEST_DATABASE_URL pointing at a scratch production database refused, its data intact. |
| AI-008 | #36 | With AI_MOCK=false and no model: trip generation, reviews with comments and review analysis succeed through the rules; scans answer "not sure" (documented); the demo seed completes. | Met | tests/test_ai_production_settings.py (planning follows the chosen interests and cities, sentiment reads the text, review with comment 201, scan "not sure", logs carry counts and no review text); repeated Phase 1 integration run: trip generation 201 on live and demo settings, review 201 (negative), review analysis 200, demo seed completes with the shared sample trip, 0 responses with status 500, no review text or guest name in the logs. |

## Working together

Settings passed explicitly to the API, the migrations and the scripts, on scratch databases; run again after #36. "Live" = ENVIRONMENT=prod with Paymob (placeholder keys) and no DEMO_MODE; "Demo" = ENVIRONMENT=prod, DEMO_MODE=true, fake payments. AI_MOCK=false and no model in both.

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

What this shows: the production checks (SEC-002) also guard `alembic` and the scripts; the payment rules (SEC-001) and the demo mode fit the seed rules (SEC-010); AI routes stay unmounted in both modes (SEC-003); input limits hold under production settings (BE-001); the test guard (DB-001) protects a database configured like production; and with production AI settings the main journeys work from real input, with fallbacks logged without personal data (AI-008).

## Regressions and gaps found during Phase 1

1. **AI-008 — production AI settings broke trip planning and reviews (High, release blocker). Fixed in #36.** Not caused by a wrong fix: the planner and sentiment always needed AI_MOCK=true, and SEC-002 made that impossible in production. They now always use their rule-based versions; AI_MOCK only gives fixed sample answers and stays refused in production.
2. **SEC-017 — /docs, /redoc and /openapi.json public in production (Low). Open, Phase 2.** Was scenario SC-020 under SEC-002 but not in its fix list.
3. **Two stale texts in app/core/config.py** (a comment naming `check_production`, and the EXPOSE_AI_ROUTES message saying the routes "have no login"). Fixed in #36.

No other regression: the 125 baseline tests still pass, except two Paymob tests changed on purpose in #30 (fake-complete now 404 instead of 409 under Paymob; no silent fallback). The frontend needed only regenerated API types.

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
- **Remaining risk:** The re-audit found AI-008 (production AI settings broke planning and reviews; fixed in #36, with the two stale texts in app/core/config.py) and SEC-017 (/docs public, open). JWT_SECRET strength is checked by length only.

### SEC-010 — Seed script creates an admin with a published password; no safe first-admin bootstrap

- **Pull request(s):** #31, #32
- **What changed:** `scripts/seed.py` decides from the environment: dev/test as before; prod without DEMO_MODE refuses sample data; a demo server needs `SEED_PASSWORD` (12+ characters, not the dev one) and seeds no admin. `--catalog` (#32) seeds only the real reference data (cities, interests, places, search examples, ready-made trips) anywhere. New `scripts/create_admin.py` creates an admin from ADMIN_EMAIL with ADMIN_PASSWORD or a hidden prompt.
- **Verification:** tests/test_seed_admin.py; integration run: live full seed refused, `--catalog` gave 9 cities and 39 places with 0 hotels and 0 companies, create_admin worked and refused a short/dev password, the dev admin login returned 401; demo seed refused without SEED_PASSWORD, with it: 7 sample users, 0 admins, sample logins only with SEED_PASSWORD.
- **Remaining risk:** The demo seed needed AI-008 (#36) to finish; it now completes. No way to reset or disable an admin except the database (SEC-013, no admin user management). On AWS, create_admin needs a one-off task or ECS exec.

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

### AI-008 — With production AI settings, trip planning and review analysis return 500

- **Pull request(s):** #36
- **What changed:** `plan_trip` and `analyze` always use their rule-based versions, built from the traveler's interests, cities, days and budget with the real places and offers, and from the review text itself. `AI_MOCK` now only gives the recognizer's fixed sample answer and stays refused in production; without a vision model a scan answers "not sure". New `app/ai/fallback.py` logs which feature answered without a model, why, and counts only (WARNING the first time per feature and process, then INFO). Also fixed the two stale texts in app/core/config.py.
- **Verification:** tests/test_ai_production_settings.py (planning follows the chosen interests and cities, sentiment reads the text, review with comment 201, scan "not sure", logs carry counts and no review text); repeated Phase 1 integration run: trip generation 201 on live and demo settings, review 201 (negative), review analysis 200, demo seed completes with the shared sample trip, 0 responses with status 500, no review text or guest name in the logs.
- **Remaining risk:** Without a vision model, scans can't recognise anything ("not sure" plus the admin queue). Only the first fallback per feature is visible until logging is configured (OBS-001). The planner and sentiment have no model version yet; their quality is the rules' quality (AI-004).

## Remaining risks and unverified behaviour

- **Real money:** Paymob has never been run against its sandbox (BE-009); the callback amount is not checked (BE-008). The integration runs used placeholder Paymob keys and never reached Paymob.
- **AI on servers:** without a vision model, scans can't recognise anything ("not sure" and the admin queue). Planner and sentiment quality is the rules' quality; model behaviour is unverified (no key in this environment; AI-004).
- **Logging:** only the first fallback per feature and process is visible until logging is configured (OBS-001).
- **Settings:** JWT_SECRET strength is checked by length only; READONLY_DATABASE_URL is not yet required in production (SEC-004); /docs public (SEC-017).
- **Admin accounts:** an admin can't be reset or disabled except in the database (SEC-013); on AWS, `create_admin` needs a one-off task or ECS exec (to document with AWS-004).
- **Demo site:** all sample accounts share SEED_PASSWORD, so anyone given it can sign in as any sample company or traveler (expected for a demo).
- **Input limits:** query parameters (search boxes) have no length limit (no 500 seen); the hotels CSV import bypasses the request schemas (TEXT columns, no 500).
- **Test guard:** relies on the `_test` naming convention.
- **Team setup:** teammates who exported DATABASE_URL for tests must use TEST_DATABASE_URL; AI owners need an admin login in Swagger; AI_MOCK=true in a local `.env` now only affects scans.

## Changes to the tracking documents

- Status: SEC-001, SEC-002, SEC-003, SEC-010, BE-001, DB-001 and AI-008 → **Resolved** with PR references (16, category files, 18, 20).
- New issues from the re-audit: AI-008 (Phase 1, resolved), SEC-017 (Phase 2, open).
- Notes added to SEC-015 (phone part fixed by #34; website validation still open) and BE-007 (probe path no longer reaches the file save).
- Scenarios: 12 re-tested (SC-002, SC-003, SC-004, SC-010, SC-011, SC-012, SC-020, SC-021, SC-029, SC-030, SC-043, SC-049) and 8 added (SC-064 to SC-071) in 17.
- Scores: Security 28 → 48, Backend 66 → 70, Database 58 → 64, Testing 64 → 70, AI 48 → 52; overall 49 → 51.
- Counts: 95 issues, 7 resolved, 29 open release blockers. Recommendation unchanged: **NOT READY**.

## Next step

Phase 2 (access control and data exposure), starting with SEC-004 — after your approval. SEC-004 needs a design decision first (SQL parser, a restricted Postgres role, or both).
