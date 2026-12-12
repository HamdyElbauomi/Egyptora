# 22 — Phase 2 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-12 after Phase 2 at main 262f7fa · these documents change no application code.

## Verdict

**Phase 2 is complete.** Its nine issues (SEC-004, SEC-006, SEC-005, BL-001, SEC-013, SEC-007, SEC-012, SEC-015, SEC-017) are resolved and verified, on their own and together with the Phase 1 fixes. FE-004 (Phase 9) was resolved with SEC-007. Every backend and frontend check passes on main (262f7fa).

The re-audit found no regression and no new issue. No Security release blocker is left. The overall recommendation is still **NOT READY**: 24 open release blockers in Phases 3–8.

Phase 3 has not started.

## Timeline

Dates are merge dates in UTC.

| Date | Step | PR |
|---|---|---|
| 2026-11-30 | SEC-004 parse-tree SQL check; read-only database user | #37 |
| 2026-11-30 | SEC-006 private files through signed links | #38 |
| 2026-11-30 | SEC-005 rate limits, quotas, account lock | #39 |
| 2026-11-30 | BL-001 reviews only from finished, paid stays | #40 |
| 2026-12-06 | SEC-013 email confirmation and password reset | #41 |
| 2026-12-06 | SEC-007 revocable sessions, single-use refresh tokens (and FE-004) | #42 |
| 2026-12-12 | SEC-017 API docs hidden in production | #43 |
| 2026-12-12 | SEC-015 company website must be an http(s) link | #44 |
| 2026-12-12 | SEC-012 no account enumeration by timing | #45 |
| 2026-12-12 | Re-audit, integration run repeated, documents updated | #28 (docs) |

## Checks on main 262f7fa

| Check | Result |
|---|---|
| Backend tests | 332 passed (217 after Phase 1); coverage 95% |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | No new upgrade operations; head is 0010 (`user_sessions`) |
| pip-audit (requirements.txt, requirements-dev.txt) | No known vulnerabilities |
| Frontend lint, typecheck, unit tests, build | Pass; 19 tests; JS chunk 659.67 kB (652.58 kB after Phase 1) |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #37–#45 | `test` and `frontend` passed on every PR |

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| SEC-004 | #37 | Both bypass queries are rejected; with the read-only role, `SELECT 1 FROM users` fails with permission denied. | Met | tests/test_sql_guard.py (the audit bypasses, quoted and escaped names, sub-queries, CTEs, functions; the read-only role refuses the bypass even without the checker; the role script is safe to re-run); integration run: the read-only user gets `permission denied for table users` for the comma-join bypass and `cannot execute UPDATE in a read-only transaction`; demo hotel search returned 4 results and `pg_stat_activity` showed it ran as the read-only user. |
| SEC-006 | #38 | Unauthenticated GET of a license URL returns 401/403; owner and admin can download it. | Met, by design: the stored URL returns 404; only a signed link that expires in 15–30 minutes opens the file, given to the owner and admin only (`<img>` and `<a>` cannot send a login header; same model as S3 presigned URLs) | tests/test_private_files.py (owner, admin, other users, expired, tampered, path traversal); integration run: signed licence link 200 without a login, the stored `/uploads/companies/...` path 404, scan photo at `/uploads/scans` 404, tampered link 403. |
| SEC-005 | #39 | Exceeding configured limits returns 429; limits documented; tests cover auth and one AI route. | Met | tests/test_rate_limits.py; integration run with 2 workers: 22 wrong sign-ins from one IP → 20 × 401 then 429 with Retry-After, `rate_limit_hits` holds hashed keys only. |
| BL-001 | #40 | Review without a finished paid booking → 403; second review for the same booking → 409. | Met | tests/test_reviews_stats.py (only finished, paid stays; one review per booking); integration run on the demo server: reviewing a stay booked a moment ago 403, the seeded finished stay 201 (sentiment negative from the text), the same stay again 409. |
| SEC-013 | #41 | Users can verify and reset; tokens expire and are single use. | Met | tests/test_email_links.py; integration run: new traveler `email_verified = False`, forgot-password 202 for known and unknown emails, no link or email body in the API log. |
| SEC-007 | #42 | After logout or password change, old refresh and access tokens are rejected. | Met | tests/test_sessions.py (11 tests), tests/test_email_links.py (reset ends sessions), frontend tokens.test.ts; integration run with 2 workers: refresh rotates, replay 401 and the newest access token 401, the user's other session untouched, logout 204 then `/me` 401 on 4 tries across workers, `user_sessions` holds hashes only. |
| SEC-012 | #45 | Login timing is similar for known/unknown emails. | Met for sign-in; sign-up keeps its 409 and is rate-limited instead (the option the audit allows) | tests/test_enumeration.py; live run against a mail server that waits 2 s: forgot-password 0.018 s for a real account and 0.004 s for an unknown one; integration run: sign-in with a wrong password 0.239 s / 0.239 s vs unknown email 0.238 s / 0.237 s. |
| SEC-015 | #44 | Invalid values return 422. | Met | tests/test_input_limits.py (javascript:, ftp:, plain text → 422; valid link, empty and blank → 201); integration run: `website=javascript:alert(1)` 422, https link 201. |
| SEC-017 | #43 | With ENVIRONMENT=prod, /docs, /redoc and /openapi.json return 404. | Met | tests/test_settings.py starts the real app with complete production settings: the three paths 404 and `/health` 200; integration run: 404 404 404. |
| FE-004 | #42 | Other tabs update within a second. | Met | frontend src/auth/tokens.test.ts; browser check with two tabs: the second tab signed in from the first, "Sign out on all devices" signed out both. |

## Working together

The Phase 1 integration run, repeated with the Phase 2 checks added: a scratch role and two scratch databases, settings passed explicitly (no `.env`), everything dropped afterwards. "Live" = ENVIRONMENT=prod, Paymob placeholders, no DEMO_MODE, uvicorn with **2 workers**; "Demo" = ENVIRONMENT=prod, DEMO_MODE=true, fake payments. AI_MOCK=false and no model in both. Every Phase 1 check still gives the same result.

| Check (scratch databases, production settings, local only) | Result |
|---|---|
| Live: no READONLY_DATABASE_URL / the main user in it | Startup refused / refused |
| Live: no SMTP_HOST; RATE_LIMITS_ENABLED=false | Startup refused; refused |
| `create_readonly_role`, then again | Created; idempotent |
| Read-only user: `SELECT count(*) FROM hotel_best_price` | 0 rows (live, no hotels) |
| Read-only user: the audit bypass (comma join to users) | `permission denied for table users` |
| Read-only user: `UPDATE offers` | `cannot execute UPDATE in a read-only transaction` |
| Live: company licence link in the response | Signed `/api/v1/files/companies/...` link |
| Live: signed licence link without login / stored `/uploads/companies` path | 200 / 404 |
| Live: scan photo link (owner) / `/uploads/scans` / tampered link | 200 / 404 / 403 |
| Live: company sign-up with `website=javascript:alert(1)` / an https link | 422 with no file left on disk / 201 |
| Live: refresh twice, then replay the first refresh token | Rotates; replay 401 |
| Live: newest access token after the replay; the user's other session | 401 (session revoked); 200 (untouched) |
| Live: logout, then `/me` with that token 4 times across workers | 204; 401 401 401 401 |
| Live: `user_sessions` | 6 rows, 2 revoked (logout, refresh_reuse), only 64-character hashes |
| Live: sign-in time, wrong password vs unknown email | 0.239 s, 0.239 s vs 0.238 s, 0.237 s |
| Live: 22 wrong sign-ins from one IP in a minute | 20 × 401, then 429 with Retry-After |
| Live: `rate_limit_hits` | Hashed keys only |
| Live: new traveler | `email_verified = False` |
| Live: forgot password, known / unknown email | 202 / 202, same words |
| Live: email links or bodies in the API log | 0 (sending failed on purpose: logged without the address) |
| Live: `/docs`, `/redoc`, `/openapi.json` | 404, 404, 404 |
| Demo: review a stay booked a moment ago / the seeded finished stay / the same stay again | 403 / 201 (negative) / 409 |
| Demo: hotel search; who ran the SQL (`pg_stat_activity`) | 4 results ("Hotels in Luxor with breakfast"); the read-only user |
| Demo: book → company confirms → pay → test card | Booking `paid`, provider `fake` |
| Responses with status 500 in the live and demo API logs | 0 and 0 |
| Review text or reviewer name in any log | 0 |
| Browser, two tabs (local stack) | Second tab signed in from the first; "Sign out on all devices" signed out both; old refresh token 401 |

## Regressions and gaps found during Phase 2

No regression: every Phase 1 check gives the same result, and the 217 tests from Phase 1 still pass. Points checked where the fixes meet:

1. **Sessions (SEC-007) and password reset (SEC-013):** a reset ends every session, a password change all but the current one; covered by tests.
2. **Sessions and rate limits (SEC-005):** two tabs refreshing together stay signed in (60 s grace and the tabs share their tokens); the refresh limit (per IP) is far above normal use.
3. **Account lock (SEC-005) and enumeration (SEC-012):** the lock is keyed on the email whether or not it has an account, so a locked answer does not reveal accounts either.
4. **Signed file links (SEC-006) and sign-out (SEC-007):** a signed link keeps working until it expires (15–30 minutes) even after sign-out, like an S3 presigned URL. Accepted by design.
5. **Found and fixed inside SEC-012:** the forgot-password email was sent before the answer, so a slow mail server would have made answers for real accounts slower. It is now sent after the answer.

Not part of Phase 2 but noted: the sign-up confirmation email is still sent before the answer, so a slow mail server slows sign-up (no security effect; retries are REL-004). Everyone must sign in again once after migration 0010.

## Owner decisions recorded

- **2026-12-12: no real payments for now.** Live payments stay switchable (Paymob code and production checks remain), but are not run against Paymob; the demo keeps fake payments. Phase 3 verifies BE-009 with Paymob's documented callback format in tests (18_REMEDIATION_ROADMAP.md).

## Remaining risks before launch (outside Phase 2)

- SMTP settings must be filled on the server, or sign-up confirmation and password reset cannot work (production refuses to start without SMTP_HOST).
- `scripts.create_readonly_role` must run on every server after `alembic upgrade head` (documented in the README).
- Behind a load balancer, uvicorn must trust the balancer's forwarded IP, or every visitor shares one rate-limit bucket.
- Security headers (SEC-009) and upload content checks (SEC-011) are still open (not blockers).

## Issue details

### SEC-004 — NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names)

- **Pull request(s):** #37
- **What changed:** The hand-written keyword checks were replaced by a sqlglot parse tree: one SELECT only, every table must be `hotel_best_price` (comma joins, sub-queries, CTEs and quoted or U&-escaped names to any other table are refused), and only allow-listed functions. The generated SQL runs through a separate PostgreSQL user (`READONLY_DATABASE_URL`, created by `scripts.create_readonly_role`) that can read only that view, in a read-only transaction with a statement timeout. Production refuses to start without that URL or with the main user in it.
- **Verification:** tests/test_sql_guard.py (the audit bypasses, quoted and escaped names, sub-queries, CTEs, functions; the read-only role refuses the bypass even without the checker; the role script is safe to re-run); integration run: the read-only user gets `permission denied for table users` for the comma-join bypass and `cannot execute UPDATE in a read-only transaction`; demo hotel search returned 4 results and `pg_stat_activity` showed it ran as the read-only user.
- **Remaining risk:** None found. A new AI-written query shape that the parser refuses falls back to the rules, which the tests cover.

### SEC-006 — Company license documents and traveler scan photos are publicly readable

- **Pull request(s):** #38
- **What changed:** Uploads are split into public folders (place photos, served as before) and private ones (company licences, scan photos), which are no longer mounted. Private files are opened through `/api/v1/files/...` links signed with HMAC that expire after 15 to 30 minutes, the same model as S3 presigned URLs, so `<img>` and `<a>` keep working. Responses carry the signed link (the `FileUrl` serializer), the stored value never leaves the server.
- **Verification:** tests/test_private_files.py (owner, admin, other users, expired, tampered, path traversal); integration run: signed licence link 200 without a login, the stored `/uploads/companies/...` path 404, scan photo at `/uploads/scans` 404, tampered link 403.
- **Remaining risk:** On AWS this moves to private S3 with presigned URLs (AWS-001); the link format is already the same shape.

### SEC-005 — No rate limiting or brute-force protection anywhere

- **Pull request(s):** #39
- **What changed:** Postgres-backed rate limits (shared by every worker and server, keys stored as hashes): per IP on sign-in (20/min), sign-up (10/h), company sign-up (5/h), refresh, password reset and email links; per user on AI, scans, uploads and reviews, with daily quotas on model-backed features. An account is locked for 15 minutes after 10 wrong passwords, whatever the IP. Answers are 429 with `Retry-After`. Production refuses `RATE_LIMITS_ENABLED=false`.
- **Verification:** tests/test_rate_limits.py; integration run with 2 workers: 22 wrong sign-ins from one IP → 20 × 401 then 429 with Retry-After, `rate_limit_hits` holds hashed keys only.
- **Remaining risk:** Behind a load balancer, uvicorn must trust its forwarded IP (documented in the README); AWS WAF rate rules add a first line (AWS-003).

### BL-001 — Anyone can post unlimited reviews and move a company's trust score

- **Pull request(s):** #40
- **What changed:** A review needs a paid booking with the company whose stay has ended, one review per booking (unique constraint). The trust score only moves on such reviews.
- **Verification:** tests/test_reviews_stats.py (only finished, paid stays; one review per booking); integration run on the demo server: reviewing a stay booked a moment ago 403, the seeded finished stay 201 (sentiment negative from the text), the same stay again 409.
- **Remaining risk:** None found.

### SEC-013 — No email verification and no password reset

- **Pull request(s):** #41
- **What changed:** Sign-up sends an email confirmation link; a traveler must confirm before booking and the admin can approve a company only once its email is confirmed. Forgot-password sends a reset link (30 minutes, single use, at most 3 per address per hour) and answers the same for every email. Links are random tokens stored as hashes, used once. Production requires SMTP_HOST; emails are never logged there.
- **Verification:** tests/test_email_links.py; integration run: new traveler `email_verified = False`, forgot-password 202 for known and unknown emails, no link or email body in the API log.
- **Remaining risk:** SMTP settings must be filled on the server before launch (Amazon SES or another SMTP service). Emails are not retried if the mail server is down (REL-004).

### SEC-007 — Access and refresh tokens cannot be revoked; password change keeps old sessions alive

- **Pull request(s):** #42
- **What changed:** Every sign-in creates a server-side session (`user_sessions`, migration 0010); access and refresh tokens carry its id and every request checks it is active. Sign-out ends both tokens at once; `POST /auth/logout-all` ends every session; a password change signs out the other devices and a reset signs out all of them. Refresh tokens are single use and rotate; a replayed old one revokes the session (60 s grace for two tabs refreshing together). Only hashes of token ids are stored. Tokens from before the change are refused (everyone signs in once after the upgrade).
- **Verification:** tests/test_sessions.py (11 tests), tests/test_email_links.py (reset ends sessions), frontend tokens.test.ts; integration run with 2 workers: refresh rotates, replay 401 and the newest access token 401, the user's other session untouched, logout 204 then `/me` 401 on 4 tries across workers, `user_sessions` holds hashes only.
- **Remaining risk:** None found. Each authenticated request now makes one primary-key lookup.

### SEC-012 — Account enumeration and timing differences on login/registration

- **Pull request(s):** #45
- **What changed:** A sign-in with an unknown email checks a stand-in bcrypt hash with the same cost (it never matches), so it takes as long as a wrong password. The forgot-password email goes out as a background task after the answer. Sign-up still answers 409 for a taken email (the form needs to say so); as the audit allows, it is rate-limited instead (10 per hour per IP, SEC-005).
- **Verification:** tests/test_enumeration.py; live run against a mail server that waits 2 s: forgot-password 0.018 s for a real account and 0.004 s for an unknown one; integration run: sign-in with a wrong password 0.239 s / 0.239 s vs unknown email 0.238 s / 0.237 s.
- **Remaining risk:** Sign-up enumeration stays possible at 10 tries per hour per IP (accepted trade-off). The first unknown sign-in in each server process takes one extra hash while the stand-in is made.

### SEC-015 — Company sign-up form fields not validated (website, phone)

- **Pull request(s):** #44
- **What changed:** The company sign-up website is validated with the same `HttpUrl` rule as the profile update: anything but an http(s) link is a 422, an empty field is stored as nothing. The phone limit came with BE-001 (#34).
- **Verification:** tests/test_input_limits.py (javascript:, ftp:, plain text → 422; valid link, empty and blank → 201); integration run: `website=javascript:alert(1)` 422, https link 201.
- **Remaining risk:** Rows saved before the fix are not re-checked; the launch uses a new database.

### SEC-017 — API docs (/docs, /redoc, /openapi.json) are public in production

- **Pull request(s):** #43
- **What changed:** With ENVIRONMENT=prod the app is created without `/docs`, `/redoc` and `/openapi.json`. Development keeps them; the frontend generates its types from a development server.
- **Verification:** tests/test_settings.py starts the real app with complete production settings: the three paths 404 and `/health` 200; integration run: 404 404 404.
- **Remaining risk:** None found. Swagger is still available on a development server (for example to show the API in a presentation).

### FE-004 — Sign-out in one tab is not reflected in other tabs

- **Pull request(s):** #42
- **What changed:** Fixed with SEC-007: tabs share one session through the browser `storage` event, so signing in, out or refreshing in one tab applies to the others at once, and a tab never keeps a refresh token another tab has replaced.
- **Verification:** frontend src/auth/tokens.test.ts; browser check with two tabs: the second tab signed in from the first, "Sign out on all devices" signed out both.
- **Remaining risk:** None found.
