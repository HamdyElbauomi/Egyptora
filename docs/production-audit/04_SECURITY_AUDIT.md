# 04 — Security Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-14 after Phase 6 at main 41706e1 · these documents change no application code.

Scope: authentication, authorisation, input validation, uploads, payments, AI endpoints, configuration, dependencies. Only safe, local, non-destructive probes were run.

What works well (evidence):
- Passwords hashed with bcrypt (`app/core/security.py:14-19`).
- SQLAlchemy ORM/bound parameters everywhere except the AI SQL path; no string-built SQL found in modules other than `ai_quality`.
- Upload names are random UUIDs; size limits on images (5 MB) and documents (10 MB) (`app/core/storage.py:17-18`).
- Paymob callbacks require a valid HMAC (compare_digest) before anything changes.
- `pip-audit`: no known vulnerabilities; `npm audit`: 0 vulnerabilities.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 2 | 5 | 5 | 5 | 0 | 17 | 8 | 15 | 0 |

**Category score after Phase 6: 78 / 100** (baseline 28). All eight Security release blockers are fixed and verified (Phases 1–2), plus revocable sessions (SEC-007), no enumeration by timing (SEC-012), validated company links (SEC-015), hidden API docs (SEC-017), an append-only audit trail (SEC-014), uploads checked by content and re-encoded (SEC-011) and share links without private notes, with optional expiry (SEC-016). Still open, none blocking: security headers (SEC-009) and the other Medium/Low items.

Baseline evidence: Good basics: bcrypt, parameterised ORM queries, random upload names, role re-read from DB, 0 known vulnerable dependencies (pip-audit, npm audit). Two Critical issues (fake payments SEC-001, default JWT secret SEC-002) and five High issues (public AI routes, SQL-guard bypass, no rate limits, public private documents, seeded admin).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| SEC-001 | Fake payment provider is the default and the silent fallback | Critical | Yes | Confirmed | Small | Resolved (#30) |
| SEC-002 | No production settings validation: default JWT secret, AI mock, exposed AI routes | Critical | Yes | Confirmed | Small | Resolved (#29) |
| SEC-003 | Internal AI endpoints are public and unauthenticated | High | Yes | Confirmed | Small | Resolved (#33) |
| SEC-004 | NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names) | High | Yes | Confirmed | Medium | Resolved (#37) |
| SEC-005 | No rate limiting or brute-force protection anywhere | High | Yes | Confirmed | Medium | Resolved (#39) |
| SEC-006 | Company license documents and traveler scan photos are publicly readable | High | Yes | Confirmed | Medium | Resolved (#38) |
| SEC-007 | Access and refresh tokens cannot be revoked; password change keeps old sessions alive | Medium | No | Confirmed | Medium | Resolved (#42) |
| SEC-008 | Tokens stored in localStorage with no Content-Security-Policy | Medium | No | Confirmed | Medium | Open |
| SEC-009 | No security headers (HSTS, CSP, X-Content-Type-Options, frame protection) | Medium | No | Confirmed | Small | Open |
| SEC-010 | Seed script creates an admin with a published password; no safe first-admin bootstrap | High | Yes | Confirmed | Small | Resolved (#31, #32) |
| SEC-011 | Uploaded file type is trusted from the client header | Low | No | Confirmed | Small | Resolved (#81) |
| SEC-012 | Account enumeration and timing differences on login/registration | Low | No | Confirmed | Small | Resolved (#45) |
| SEC-013 | No email verification and no password reset | Medium | Yes | Confirmed | Medium | Resolved (#41) |
| SEC-014 | No audit trail for admin and company actions | Medium | No | Confirmed | Medium | Resolved (#74) |
| SEC-015 | Company sign-up form fields not validated (website, phone) | Low | No | Confirmed | Small | Resolved (#44) |
| SEC-016 | Shared-trip links never expire and expose private notes | Low | No | Confirmed | Small | Resolved (#83) |
| SEC-017 | API docs (/docs, /redoc, /openapi.json) are public in production | Low | No | Confirmed | Small | Resolved (#43) |

## Findings

### SEC-001 — Fake payment provider is the default and the silent fallback

| Field | Value |
|---|---|
| Issue ID | SEC-001 |
| Category | Security |
| Severity | Critical |
| Release blocker | Yes |
| Status | Resolved (#30) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 1 |

- **Location:** app/core/config.py:57 (`payment_provider = "fake"`); app/modules/payments/providers.py:156-157 `current_provider()`; app/modules/payments/router.py:56-68 `fake_complete`
- **Current behavior:** Unless PAYMENT_PROVIDER=paymob AND all four PAYMOB_ keys are set, every payment uses FakeProvider. A traveler can then call POST /payments/{id}/fake-complete with `{"success": true}` and the booking becomes `paid` with no money collected. A typo or one missing key in production silently switches to fake payments.
- **Expected behavior:** In production the fake provider and the fake-complete endpoint must not exist. A misconfigured payment provider must stop the app from starting (or make /pay return 503), never fall back to fake.
- **Evidence:** `return PaymobProvider() if settings.paymob_ready else FakeProvider()`; the fake-complete route only checks `payment.provider != "fake"`. Verified end to end in a browser: book → confirm → test card → booking `paid`.
- **Reproduction steps:** Run the API without PAYMOB_ keys, book an offer, have the company confirm, POST /api/v1/bookings/{id}/pay, then POST /api/v1/payments/{payment_id}/fake-complete {"success": true}. GET /bookings/{id} shows status `paid`.
- **Root cause:** The demo-friendly default was never tied to an environment check (`settings.environment` is unused, see SEC-002).
- **Impact:** Free stays: companies see bookings as paid and honour them; revenue loss and disputes.
- **Recommended fix:** Allow `fake` only when ENVIRONMENT is dev/test. In prod, require PAYMENT_PROVIDER=paymob and all keys at startup (fail fast). Do not register the fake-complete route in prod.
- **Acceptance criteria:** With ENVIRONMENT=prod: the app refuses to start without complete Paymob settings; POST /payments/{id}/fake-complete returns 404; a booking can only become `paid` through a verified Paymob callback.
- **Verification method:** Unit test for settings validation in prod; API test that fake-complete is absent in prod; existing booking tests still pass in test env.

#### Resolution (Phase 1, verified 2026-11-30 on main 02f4f1d)

- **Pull request(s):** #30
- **What changed:** `PAYMENT_PROVIDER` is `fake | paymob` and is exactly the provider used: no fallback. `paymob` with any key missing stops startup in every environment, naming the missing keys. In production `fake` is refused unless `DEMO_MODE=true` (the agreed design for a demo site); `DEMO_MODE` with `paymob` is refused. `POST /payments/{id}/fake-complete` returns 404 unless `PAYMENT_PROVIDER=fake`.
- **Verification:** tests/test_settings.py and tests/test_bookings.py (left-over fake payment can't be completed after switching); integration run: missing PAYMOB_HMAC_SECRET → refused naming it; live settings: fake-complete → 404; demo settings: book → company confirms → pay (provider fake) → test card → booking `paid`.
- **Remaining risk:** Acceptance deviation by decision: fake payments are allowed in production with DEMO_MODE=true. Real-money safety still depends on BE-009 (Paymob never run against its sandbox) and BE-008 (callback amount not checked).

### SEC-002 — No production settings validation: default JWT secret, AI mock, exposed AI routes

| Field | Value |
|---|---|
| Issue ID | SEC-002 |
| Category | Security |
| Severity | Critical |
| Release blocker | Yes |
| Status | Resolved (#29) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 1 |

- **Location:** app/core/config.py:15 (`environment` never read anywhere), :21 (`jwt_secret` default), :27 (`ai_mock=True`), :29 (`expose_ai_routes=True`)
- **Current behavior:** If JWT_SECRET is not provided, the app signs tokens with a secret that is public in the repository. Nothing checks the environment, so a production container with a missing variable starts normally.
- **Expected behavior:** Startup validation for ENVIRONMENT=prod: refuse a missing/default/short JWT secret, AI_MOCK=true, EXPOSE_AI_ROUTES=true, default DATABASE_URL credentials, localhost CORS origins and FRONTEND_URL/PUBLIC_API_URL.
- **Evidence:** `jwt_secret` has a hard-coded default string committed in the repository (value not repeated here); `grep settings.environment app/` returns nothing.
- **Reproduction steps:** Start the API with no .env; sign a token with the default secret and `{"sub": "<admin id>", "type": "access"}`; call GET /api/v1/admin/stats → 200.
- **Root cause:** Settings were designed for local development only.
- **Impact:** Anyone can forge an admin token (full takeover) if the variable is forgotten once.
- **Recommended fix:** Add a pydantic `model_validator` (or a startup check) that enforces prod rules; document required variables; keep dev defaults only for ENVIRONMENT=dev/test.
- **Acceptance criteria:** Starting with ENVIRONMENT=prod and any unsafe value exits with a clear error naming the variable.
- **Verification method:** Unit tests for each rejected setting.

#### Resolution (Phase 1, verified 2026-11-30 on main 02f4f1d)

- **Pull request(s):** #29
- **What changed:** `ENVIRONMENT` is `dev | test | prod`. `get_settings()` runs `check_settings()`: with `prod` it stops startup and lists every problem at once (dev JWT secret or under 32 characters, AI_MOCK, EXPOSE_AI_ROUTES, no or the development DB password, non-https or localhost CORS_ORIGINS / FRONTEND_URL / PUBLIC_API_URL, CORS `*`). A plain `UnsafeSettingsError` names variables only; pydantic's error would have printed values.
- **Verification:** tests/test_settings.py; integration run on a scratch database: each unsafe value stops startup, three problems listed at once, no value echoed, `alembic upgrade head` with the dev DB password also refused (scripts and migrations go through the same settings).
- **Remaining risk:** The re-audit found AI-008 (production AI settings broke planning and reviews; fixed in #36, with the two stale texts in app/core/config.py) and SEC-017 (/docs public, open). JWT_SECRET strength is checked by length only.

### SEC-003 — Internal AI endpoints are public and unauthenticated

| Field | Value |
|---|---|
| Issue ID | SEC-003 |
| Category | Security |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#33) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 1 |

- **Location:** app/main.py:96-98; app/ai/*.py routers (`/ai/plan`, `/ai/chat`, `/ai/ask`, `/ai/nl2sql`, `/ai/recognize`, `/ai/sentiment`); .env.example sets EXPOSE_AI_ROUTES=true
- **Current behavior:** Six /api/v1/ai/* routes are mounted with no authentication by default. With USE_LLM=true each call spends model quota (vision calls for /ai/recognize).
- **Expected behavior:** AI test routes off in production, or admin-only.
- **Evidence:** POST /api/v1/ai/nl2sql and /api/v1/ai/chat returned 200 without a token during the audit.
- **Reproduction steps:** curl -X POST localhost:8000/api/v1/ai/nl2sql -H 'content-type: application/json' -d '{"question":"hotel in luxor"}' → 200.
- **Root cause:** Routes added for the AI owners to test in Swagger; default left on.
- **Impact:** Anonymous users can exhaust the shared model quota (the free tier allows ~50 requests/day), taking chat, search, scan and Q&A down for everyone; cost exposure on paid models.
- **Recommended fix:** Default expose_ai_routes to False; when enabled, protect with require_role("admin"); reject True in prod (SEC-002).
- **Acceptance criteria:** Without admin token, every /api/v1/ai/* route returns 401/404 in prod configuration.
- **Verification method:** API test for each AI route with no token, traveler token and admin token.

#### Resolution (Phase 1, verified 2026-11-30 on main 02f4f1d)

- **Pull request(s):** #33
- **What changed:** `EXPOSE_AI_ROUTES` defaults to false; when on, the six /api/v1/ai/* routes need an admin token. Production already refuses `EXPOSE_AI_ROUTES=true` (#29). The app's own features reach the AI through their own routes.
- **Verification:** tests/test_ai_routes.py (401 without login, 403 traveler and company, 200 admin, absent by default); integration run: live and demo settings → /ai/nl2sql and /ai/chat 404 with or without an admin token.
- **Remaining risk:** None found. The AI owners now sign in as admin in Swagger to use these routes.

### SEC-004 — NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names)

| Field | Value |
|---|---|
| Issue ID | SEC-004 |
| Category | Security |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#37) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | AI-003 |
| Remediation phase | 2 |

- **Location:** app/modules/ai_quality/service.py:35 (`TABLE_REF`), :56-61 (allow-list check), :66-67 (read-only engine falls back to the main DB user)
- **Current behavior:** The allow-list only inspects names that follow FROM/JOIN and start with a letter. `FROM hotel_best_price h, users u` and `FROM "users"` pass check_sql(). run_readonly() executes them on the main database user.
- **Expected behavior:** Only hotel_best_price and offers can be read, whatever the SQL shape; the AI query runs as a database role that cannot read users, payments or bookings even if the guard fails.
- **Evidence:** During the audit check_sql accepted both shapes, and run_readonly returned rows when a condition on a column of the users table was true and 0 rows when it was false: a working yes/no oracle over the users table (local dev DB, read-only).
- **Reproduction steps:** python -c "from app.modules.ai_quality.service import check_sql; check_sql('SELECT hotel_id FROM hotel_best_price, users')" — no exception.
- **Root cause:** Regex-based SQL validation; READONLY_DATABASE_URL optional.
- **Impact:** With USE_LLM=true, a traveler's question can steer the model (prompt injection) into such SQL and infer password hashes, emails or booking data one bit per search from which hotels come back. Admin-fixed SQL takes the same path.
- **Recommended fix:** Parse SQL with a real parser (e.g. sqlglot) and allow only an AST over the two relations; create a dedicated Postgres role with SELECT only on hotel_best_price/offers and make READONLY_DATABASE_URL mandatory in prod.
- **Acceptance criteria:** Both bypass queries are rejected; with the read-only role, `SELECT 1 FROM users` fails with permission denied.
- **Verification method:** Unit tests with a bypass corpus (comma join, quoted identifiers, schema-qualified names, set operations, functions); integration test with the restricted role.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #37
- **What changed:** The hand-written keyword checks were replaced by a sqlglot parse tree: one SELECT only, every table must be `hotel_best_price` (comma joins, sub-queries, CTEs and quoted or U&-escaped names to any other table are refused), and only allow-listed functions. The generated SQL runs through a separate PostgreSQL user (`READONLY_DATABASE_URL`, created by `scripts.create_readonly_role`) that can read only that view, in a read-only transaction with a statement timeout. Production refuses to start without that URL or with the main user in it.
- **Verification:** tests/test_sql_guard.py (the audit bypasses, quoted and escaped names, sub-queries, CTEs, functions; the read-only role refuses the bypass even without the checker; the role script is safe to re-run); integration run: the read-only user gets `permission denied for table users` for the comma-join bypass and `cannot execute UPDATE in a read-only transaction`; demo hotel search returned 4 results and `pg_stat_activity` showed it ran as the read-only user.
- **Remaining risk:** None found. A new AI-written query shape that the parser refuses falls back to the rules, which the tests cover.


### SEC-005 — No rate limiting or brute-force protection anywhere

| Field | Value |
|---|---|
| Issue ID | SEC-005 |
| Category | Security |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#39) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | AWS-004 |
| Remediation phase | 2 |

- **Location:** app/main.py (no middleware); app/modules/accounts/router.py:60-67 `login`; all AI-backed routes
- **Current behavior:** Unlimited login attempts (10 wrong passwords in a row all returned 401, no lockout or delay), unlimited registrations, bookings, reviews, scans, hotel searches and chat messages.
- **Expected behavior:** Per-IP and per-account limits on auth; per-user quotas on AI-backed and write endpoints; 429 with Retry-After.
- **Evidence:** No limiter dependency in requirements.txt; no middleware in app/main.py; the 10-attempt test above.
- **Reproduction steps:** Loop POST /api/v1/auth/login with a wrong password; every response is 401 immediately.
- **Root cause:** Not implemented yet.
- **Impact:** Credential stuffing, spam bookings to companies, model-quota exhaustion (see PERF-002), storage abuse via scans.
- **Recommended fix:** Add rate limiting at the edge (AWS WAF rate rules) and in the app (e.g. Redis-backed limiter) for auth, AI and write routes; progressive delay/lockout per account.
- **Acceptance criteria:** Exceeding configured limits returns 429; limits documented; tests cover auth and one AI route.
- **Verification method:** API tests that the N+1th request in the window gets 429.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #39
- **What changed:** Postgres-backed rate limits (shared by every worker and server, keys stored as hashes): per IP on sign-in (20/min), sign-up (10/h), company sign-up (5/h), refresh, password reset and email links; per user on AI, scans, uploads and reviews, with daily quotas on model-backed features. An account is locked for 15 minutes after 10 wrong passwords, whatever the IP. Answers are 429 with `Retry-After`. Production refuses `RATE_LIMITS_ENABLED=false`.
- **Verification:** tests/test_rate_limits.py; integration run with 2 workers: 22 wrong sign-ins from one IP → 20 × 401 then 429 with Retry-After, `rate_limit_hits` holds hashed keys only.
- **Remaining risk:** Behind a load balancer, uvicorn must trust its forwarded IP (documented in the README); AWS WAF rate rules add a first line (AWS-003).


### SEC-006 — Company license documents and traveler scan photos are publicly readable

| Field | Value |
|---|---|
| Issue ID | SEC-006 |
| Category | Security |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#38) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | AWS-001 |
| Remediation phase | 2 |

- **Location:** app/main.py:94 (`StaticFiles` mounted at /uploads, no auth); app/core/storage.py:30-45; app/modules/companies/router_portal.py:57
- **Current behavior:** Every uploaded file, including tourism licenses (business/identity documents) and travelers' photos, is served to anyone who has the URL. URLs are random but end up in API responses, logs and browser history; there is no expiry.
- **Expected behavior:** Private documents (licenses) only via an authorised endpoint or short-lived signed URL; public images stored in a public bucket separate from private ones.
- **Evidence:** `app.mount(URL_PREFIX, StaticFiles(directory=upload_root()), name="uploads")`.
- **Reproduction steps:** Register a company, take `license_doc_url` from the response, open http://localhost:8000<url> without a token → file is served.
- **Root cause:** One storage area and one public mount for all files.
- **Impact:** Leak of company legal documents and personal photos (possible faces, EXIF location — see PRIV-005).
- **Recommended fix:** Split storage: public (place images) vs private (licenses, scans). Serve private files through an endpoint that checks the owner/admin, or S3 presigned URLs (AWS-001).
- **Acceptance criteria:** Unauthenticated GET of a license URL returns 401/403; owner and admin can download it.
- **Verification method:** API tests for owner, other company, traveler, admin, anonymous.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #38
- **What changed:** Uploads are split into public folders (place photos, served as before) and private ones (company licences, scan photos), which are no longer mounted. Private files are opened through `/api/v1/files/...` links signed with HMAC that expire after 15 to 30 minutes, the same model as S3 presigned URLs, so `<img>` and `<a>` keep working. Responses carry the signed link (the `FileUrl` serializer), the stored value never leaves the server.
- **Verification:** tests/test_private_files.py (owner, admin, other users, expired, tampered, path traversal); integration run: signed licence link 200 without a login, the stored `/uploads/companies/...` path 404, scan photo at `/uploads/scans` 404, tampered link 403.
- **Remaining risk:** On AWS this moves to private S3 with presigned URLs (AWS-001); the link format is already the same shape.


### SEC-007 — Access and refresh tokens cannot be revoked; password change keeps old sessions alive

| Field | Value |
|---|---|
| Issue ID | SEC-007 |
| Category | Security |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#42) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | None |
| Remediation phase | 2 |

- **Location:** app/core/security.py:22-40; app/modules/accounts/router.py:70-88 (`refresh`, `logout` is a no-op TODO), :105-108 (password change)
- **Current behavior:** Refresh tokens live 14 days and are not rotated or stored. Logout does nothing on the server. Changing the password does not invalidate tokens. A stolen refresh token works for 14 days.
- **Expected behavior:** Refresh-token rotation with a server-side store (or a per-user token version) so logout, password change and admin actions revoke sessions.
- **Evidence:** Logout docstring: `TODO(Person 1): store revoked refresh tokens`.
- **Reproduction steps:** Log in, keep the refresh token, call /auth/logout, then /auth/refresh with the old token → new tokens.
- **Root cause:** Stateless JWT design without revocation.
- **Impact:** Session theft persists; no way to kick out a compromised account.
- **Recommended fix:** Add `token_version` on users (included in JWT and checked) or a refresh-token table with rotation and reuse detection.
- **Acceptance criteria:** After logout or password change, old refresh and access tokens are rejected.
- **Verification method:** API tests for logout, password change, reuse of a rotated refresh token.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #42
- **What changed:** Every sign-in creates a server-side session (`user_sessions`, migration 0010); access and refresh tokens carry its id and every request checks it is active. Sign-out ends both tokens at once; `POST /auth/logout-all` ends every session; a password change signs out the other devices and a reset signs out all of them. Refresh tokens are single use and rotate; a replayed old one revokes the session (60 s grace for two tabs refreshing together). Only hashes of token ids are stored. Tokens from before the change are refused (everyone signs in once after the upgrade).
- **Verification:** tests/test_sessions.py (11 tests), tests/test_email_links.py (reset ends sessions), frontend tokens.test.ts; integration run with 2 workers: refresh rotates, replay 401 and the newest access token 401, the user's other session untouched, logout 204 then `/me` 401 on 4 tries across workers, `user_sessions` holds hashes only.
- **Remaining risk:** None found. Each authenticated request now makes one primary-key lookup.


### SEC-008 — Tokens stored in localStorage with no Content-Security-Policy

| Field | Value |
|---|---|
| Issue ID | SEC-008 |
| Category | Security |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | SEC-007, SEC-009 |
| Remediation phase | 9 |

- **Location:** frontend/src/auth/tokens.ts:10-37; frontend/index.html (no CSP); no security headers from the API (see SEC-009)
- **Current behavior:** Access and 14-day refresh tokens are stored in localStorage, readable by any script running on the origin.
- **Expected behavior:** Refresh token in an httpOnly, Secure, SameSite cookie (with CSRF protection) or, at minimum, a strict CSP that limits script sources.
- **Evidence:** `localStorage.setItem(KEY, JSON.stringify(session))`.
- **Reproduction steps:** Open DevTools on the app → Application → Local Storage → `egyptora.session`.
- **Root cause:** Simplest SPA token storage.
- **Impact:** Any XSS (including through a compromised dependency) becomes full account takeover for 14 days.
- **Recommended fix:** Move the refresh token to an httpOnly cookie and keep the access token in memory; add a CSP at CloudFront/ALB.
- **Acceptance criteria:** No tokens in Web Storage; CSP header present on the SPA.
- **Verification method:** Manual check + e2e test of login/refresh after the change.

### SEC-009 — No security headers (HSTS, CSP, X-Content-Type-Options, frame protection)

| Field | Value |
|---|---|
| Issue ID | SEC-009 |
| Category | Security |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | AWS-003 |
| Remediation phase | 8 |

- **Location:** app/main.py:46-52 (only CORS middleware); GET /health response headers
- **Current behavior:** API responses carry only date/server/content-type/vary. Uploaded files are served without `X-Content-Type-Options: nosniff`.
- **Expected behavior:** HSTS, nosniff, frame-ancestors/X-Frame-Options, Referrer-Policy on the API and SPA; CSP on the SPA.
- **Evidence:** `curl -D - localhost:8000/health` shows no security headers.
- **Reproduction steps:** curl -D - http://localhost:8000/health
- **Root cause:** Not configured.
- **Impact:** Clickjacking, MIME sniffing of uploads, downgrade attacks without HSTS.
- **Recommended fix:** Add headers in CloudFront response-headers policy or a small middleware; SPA CSP via CloudFront.
- **Acceptance criteria:** Headers present on API, uploads and SPA responses.
- **Verification method:** Automated header check in staging (e.g. curl assertions in CI).

### SEC-010 — Seed script creates an admin with a published password; no safe first-admin bootstrap

| Field | Value |
|---|---|
| Issue ID | SEC-010 |
| Category | Security |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#31, #32) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 1 |

- **Location:** app/modules/accounts/seed.py:17 (`PASSWORD`, one fixed value for every seeded account); scripts/seed.py (no environment guard)
- **Current behavior:** scripts/seed.py creates admin@egyptora.dev with the password from the README. It is the only way to create an admin. Running it against production creates a known admin account.
- **Expected behavior:** Seed refuses to run when ENVIRONMENT=prod; a one-off command creates the first admin with a password from a secret.
- **Evidence:** The seed module's docstring and the README publish the shared password and the admin email.
- **Reproduction steps:** Run `python -m scripts.seed` against any database, then log in as the seeded admin with the documented password.
- **Root cause:** Dev convenience without guard.
- **Impact:** Full admin takeover if seeded in prod.
- **Recommended fix:** Guard the seed by environment; add `scripts/create_admin.py` reading email/password from env/Secrets Manager.
- **Acceptance criteria:** Seed exits with an error in prod; first admin can be created without known passwords.
- **Verification method:** Test for the guard; documented runbook.

#### Resolution (Phase 1, verified 2026-11-30 on main 02f4f1d)

- **Pull request(s):** #31, #32
- **What changed:** `scripts/seed.py` decides from the environment: dev/test as before; prod without DEMO_MODE refuses sample data; a demo server needs `SEED_PASSWORD` (12+ characters, not the dev one) and seeds no admin. `--catalog` (#32) seeds only the real reference data (cities, interests, places, search examples, ready-made trips) anywhere. New `scripts/create_admin.py` creates an admin from ADMIN_EMAIL with ADMIN_PASSWORD or a hidden prompt.
- **Verification:** tests/test_seed_admin.py; integration run: live full seed refused, `--catalog` gave 9 cities and 39 places with 0 hotels and 0 companies, create_admin worked and refused a short/dev password, the dev admin login returned 401; demo seed refused without SEED_PASSWORD, with it: 7 sample users, 0 admins, sample logins only with SEED_PASSWORD.
- **Remaining risk:** The demo seed needed AI-008 (#36) to finish; it now completes. No way to reset or disable an admin except the database (SEC-013, no admin user management). On AWS, create_admin needs a one-off task or ECS exec.

### SEC-011 — Uploaded file type is trusted from the client header

| Field | Value |
|---|---|
| Issue ID | SEC-011 |
| Category | Security |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#81) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-006 |
| Remediation phase | 6 |

- **Location:** app/core/storage.py:28-29 (`_save`)
- **Current behavior:** The extension is chosen from `file.content_type` sent by the client; content is not checked (no magic-byte check) and EXIF metadata is kept.
- **Expected behavior:** Detect type from content, re-encode images (strips EXIF and polyglots), reject mismatches.
- **Evidence:** `ext = allowed.get(file.content_type or "")`.
- **Reproduction steps:** Upload an HTML file with Content-Type image/jpeg to /api/v1/scans; it is stored as .jpg.
- **Root cause:** Header-based validation.
- **Impact:** Polyglot files stored on the public origin; combined with missing nosniff (SEC-009) older browsers may sniff.
- **Recommended fix:** Check magic bytes (the recognizer already has `mime_type()`), re-encode images with Pillow, store private files privately (SEC-006).
- **Acceptance criteria:** Mismatched uploads rejected; stored images have no EXIF.
- **Verification method:** Unit tests with mismatched files.

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #81
- **What changed:** storage: the file's first bytes must match its declared type (JPEG, PNG, WebP, PDF), otherwise 400; images are decoded and saved again with Pillow (no EXIF, polyglots or trailing data), over 40 MP or unreadable is a 400. Pillow 13 (#85, after pip-audit flagged 12.3).
- **Verification:** tests/test_upload_checks.py (a script as a JPEG, a PNG as a JPEG and a broken JPEG are 400; huge images refused). Integration run: a PNG sent as a JPEG gives 400.
- **Remaining risk:** PDFs (company licences) are checked by their first bytes only; they are private and opened only through signed links (SEC-006).


### SEC-012 — Account enumeration and timing differences on login/registration

| Field | Value |
|---|---|
| Issue ID | SEC-012 |
| Category | Security |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#45) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-005 |
| Remediation phase | 2 |

- **Location:** app/modules/accounts/router.py:45-46 (409 'Email already registered'), :64-66 (bcrypt skipped for unknown emails); app/modules/companies/router_portal.py:49-50
- **Current behavior:** Registration reveals whether an email exists; login returns faster for unknown emails (no bcrypt).
- **Expected behavior:** Uniform responses/timing, or accept enumeration on sign-up but rate-limit it (SEC-005).
- **Evidence:** Code paths above.
- **Reproduction steps:** POST /auth/register with traveler1@egyptora.dev → 409.
- **Root cause:** Common UX trade-off.
- **Impact:** Helps attackers build target lists for credential stuffing.
- **Recommended fix:** Run a dummy bcrypt check for unknown emails; rate-limit registration; consider email verification flow (SEC-013).
- **Acceptance criteria:** Login timing is similar for known/unknown emails.
- **Verification method:** Timing test (rough) and rate-limit test.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #45
- **What changed:** A sign-in with an unknown email checks a stand-in bcrypt hash with the same cost (it never matches), so it takes as long as a wrong password. The forgot-password email goes out as a background task after the answer. Sign-up still answers 409 for a taken email (the form needs to say so); as the audit allows, it is rate-limited instead (10 per hour per IP, SEC-005).
- **Verification:** tests/test_enumeration.py; live run against a mail server that waits 2 s: forgot-password 0.018 s for a real account and 0.004 s for an unknown one; integration run: sign-in with a wrong password 0.239 s / 0.239 s vs unknown email 0.238 s / 0.237 s.
- **Remaining risk:** Sign-up enumeration stays possible at 10 tries per hour per IP (accepted trade-off). The first unknown sign-in in each server process takes one extra hash while the stand-in is made.


### SEC-013 — No email verification and no password reset

| Field | Value |
|---|---|
| Issue ID | SEC-013 |
| Category | Security |
| Severity | Medium |
| Release blocker | Yes |
| Status | Resolved (#41) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | REL-004 |
| Remediation phase | 2 |

- **Location:** app/modules/accounts/router.py (no verify/forgot/reset endpoints)
- **Current behavior:** Accounts are active immediately with any email; users who forget their password cannot recover the account.
- **Expected behavior:** Email verification for travelers and companies; time-limited single-use reset tokens.
- **Evidence:** Route list in /openapi.json: only register, login, refresh, logout, me.
- **Reproduction steps:** Look for a reset endpoint in Swagger — none.
- **Root cause:** Not built.
- **Impact:** Support load, fake accounts, bookings with unreachable emails, locked-out customers.
- **Recommended fix:** Add verify-email and reset-password flows using the mailer (needs REL-004 for reliable sending).
- **Acceptance criteria:** Users can verify and reset; tokens expire and are single use.
- **Verification method:** API tests for both flows, including expired/reused tokens.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #41
- **What changed:** Sign-up sends an email confirmation link; a traveler must confirm before booking and the admin can approve a company only once its email is confirmed. Forgot-password sends a reset link (30 minutes, single use, at most 3 per address per hour) and answers the same for every email. Links are random tokens stored as hashes, used once. Production requires SMTP_HOST; emails are never logged there.
- **Verification:** tests/test_email_links.py; integration run: new traveler `email_verified = False`, forgot-password 202 for known and unknown emails, no link or email body in the API log.
- **Remaining risk:** SMTP settings must be filled on the server before launch (Amazon SES or another SMTP service). Emails are not retried if the mail server is down (REL-004). *Phase 5: emails are queued and retried, failures listed for the admin (#71).*


### SEC-014 — No audit trail for admin and company actions

| Field | Value |
|---|---|
| Issue ID | SEC-014 |
| Category | Security |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#74) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | OBS-001 |
| Remediation phase | 5 |

- **Location:** app/modules/companies/router_admin.py (approve/reject/suspend), app/modules/offers/router_admin.py (flag), app/modules/bookings/router_portal.py (confirm/reject)
- **Current behavior:** Only `companies.approved_by/approved_at` is recorded. Rejections, suspensions, offer flags, booking decisions, refunds and admin SQL fixes leave no who/when/what record.
- **Expected behavior:** Append-only audit log of security-relevant and money-relevant actions.
- **Evidence:** No audit table in migrations/versions/*.
- **Reproduction steps:** Suspend a company, then try to find who did it — only status changes.
- **Root cause:** Not designed.
- **Impact:** No accountability or forensics for disputes and incidents.
- **Recommended fix:** Add an `audit_events` table written by a small helper in the routers listed; ship to CloudWatch too.
- **Acceptance criteria:** Each listed action produces an audit row with actor, target, before/after.
- **Verification method:** API tests asserting the audit rows.

#### Resolution (Phase 5, verified 2026-12-13 on main 617befa)

- **Pull request(s):** #74
- **What changed:** app/core/audit.py: `audit_events` (migration 0021) with actor id and role, action, target, before/after and request id, written in the same transaction as the change and also as a log line. Detailed rows for company approve/reject/suspend, offer flag/unflag and price changes, booking confirm/reject/cancel (company and admin), refund retry, search SQL fixes and background job retry/dismiss; every other successful admin or company write gets a row from a middleware (actor, route, id). A trigger refuses UPDATE and DELETE (only the actor id may become NULL when a user is deleted). GET /admin/audit and Admin → Activity log.
- **Verification:** tests/test_audit.py (approval and suspension, price change, flag and unflag, booking confirm, reject and admin cancel of a paid booking, generic rows, nothing for failed or traveler requests, UPDATE/DELETE refused, the admin list, filters and 403). Integration run: rows for the staff actions on both servers; DELETE refused (append-only).
- **Remaining risk:** Rows are kept forever; include them in the retention policy (PRIV-004).


### SEC-015 — Company sign-up form fields not validated (website, phone)

| Field | Value |
|---|---|
| Issue ID | SEC-015 |
| Category | Security |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#44) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | BE-001 |
| Remediation phase | 2 |

- **Location:** app/modules/companies/router_portal.py:37 (`phone` Form without max_length; DB column String(40)), :39 (`website` free text, while PATCH /company/me uses HttpUrl)
- **Current behavior:** A phone longer than 40 characters causes a 500 (DB truncation error). Any string (e.g. `javascript:...`) is accepted as website and later rendered as a link in the admin console.
- **Expected behavior:** Same validation as CompanyUpdateIn: max 40 for phone, HttpUrl for website.
- **Evidence:** Audit probe: POST /api/v1/company/register with a 41-character phone returned 500. Form declarations vs `CompanyUpdateIn` in app/modules/companies/schemas.py:13-17. React 19 blocks `javascript:` hrefs, which limits but does not remove the stored-data risk.
- **Reproduction steps:** POST /api/v1/company/register with phone='1'*41 → 500.
- **Root cause:** Form fields declared separately from the schema.
- **Impact:** 500 errors; unsafe stored data.
- **Recommended fix:** Validate with the same types as the update schema.
- **Acceptance criteria:** Invalid values return 422.
- **Verification method:** API tests for long phone and non-http website.

- **Phase 1 re-audit note:** Partly addressed by BE-001 (#34): a phone over 40 characters is now a 422 and the website is limited to 2048 characters. Still open: the website is not validated as an http(s) URL.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #44
- **What changed:** The company sign-up website is validated with the same `HttpUrl` rule as the profile update: anything but an http(s) link is a 422, an empty field is stored as nothing. The phone limit came with BE-001 (#34).
- **Verification:** tests/test_input_limits.py (javascript:, ftp:, plain text → 422; valid link, empty and blank → 201); integration run: `website=javascript:alert(1)` 422, https link 201.
- **Remaining risk:** Rows saved before the fix are not re-checked; the launch uses a new database.


### SEC-016 — Shared-trip links never expire and expose private notes

| Field | Value |
|---|---|
| Issue ID | SEC-016 |
| Category | Security |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#83) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 6 |

- **Location:** app/modules/sharing/router.py:45-66; SharedTripOut (app/modules/sharing/schemas.py:74-85)
- **Current behavior:** A share link stays valid until the owner unshares; it includes item notes the owner may consider private.
- **Expected behavior:** Owner is told notes are shared; optional expiry.
- **Evidence:** SharedTripOut includes itinerary with notes.
- **Reproduction steps:** Share a trip with a note; open /shared/<token> anonymously.
- **Root cause:** Design choice.
- **Impact:** Minor privacy surprise.
- **Recommended fix:** Mention it in the share UI; optional expiry date.
- **Acceptance criteria:** UI text explains what is shared.
- **Verification method:** Manual review.

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #83
- **What changed:** Owner decision: notes hidden by default, optional expiry. trips.share_include_notes and share_expires_at (migration 0027); POST /trips/{id}/share takes {include_notes, expires_in_days}; the shared view and copies leave the stops' notes out unless included; an expired link is 404. The share card has the two settings and says what is shared and until when.
- **Verification:** tests/test_sharing.py (a note with a door code absent from the link and from a copy until included; the same token on re-share; an expired link 404 for view and copy). Integration run: a new link reports notes not included and an expiry 7 days ahead.
- **Remaining risk:** None found.


### SEC-017 — API docs (/docs, /redoc, /openapi.json) are public in production

| Field | Value |
|---|---|
| Issue ID | SEC-017 |
| Category | Security |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#43) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 2 |

- **Location:** app/main.py (`FastAPI(...)` keeps the default docs_url, redoc_url and openapi_url)
- **Current behavior:** Swagger UI, ReDoc and the OpenAPI schema are served in every environment, including ENVIRONMENT=prod. This was scenario SC-020, mapped to SEC-002, but SEC-002's fix list did not cover it, so it gets its own ID.
- **Expected behavior:** Docs and schema not served in production (or only behind admin sign-in).
- **Evidence:** Phase 1 integration run with complete live production settings: GET /docs → 200.
- **Reproduction steps:** Start the API with ENVIRONMENT=prod and valid settings; open /docs.
- **Root cause:** FastAPI defaults.
- **Impact:** Hands anyone the full route map, admin routes included. Low because every route still checks access.
- **Recommended fix:** Pass docs_url=None, redoc_url=None, openapi_url=None when ENVIRONMENT=prod. The frontend generates its types from a development server, so it is unaffected.
- **Acceptance criteria:** With ENVIRONMENT=prod, /docs, /redoc and /openapi.json return 404.
- **Verification method:** API test with production settings.

- **Found in:** Phase 1 re-audit, 2026-11-30, main 02f4f1d.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #43
- **What changed:** With ENVIRONMENT=prod the app is created without `/docs`, `/redoc` and `/openapi.json`. Development keeps them; the frontend generates its types from a development server.
- **Verification:** tests/test_settings.py starts the real app with complete production settings: the three paths 404 and `/health` 200; integration run: 404 404 404.
- **Remaining risk:** None found. Swagger is still available on a development server (for example to show the API in a presentation).
