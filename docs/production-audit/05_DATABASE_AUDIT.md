# 05 — Database Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-14 after Phase 6 at main 41706e1 · these documents change no application code.

Scope: 28 tables + 1 view (`hotel_best_price`), migrations 0001–0006, `app/core/database.py`, seeds, tests' database handling.

What works well (evidence):
- CI runs `alembic upgrade head && alembic check` (models and migrations match).
- Foreign keys declared everywhere with explicit ON DELETE behaviour; unique constraints on emails, share tokens, recognition labels, provider payment refs, one review per user/trip/company and one room type per hotel/company.
- Money as integers (no float rounding).

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 2 | 3 | 1 | 0 | 6 | 2 | 4 | 1 |

**Category score after Phase 6: 76 / 100** (baseline 58). The test suite can't drop a non-test database (DB-001); AI-written SQL runs as a read-only user (SEC-004); every foreign key has an index (DB-002); pool and statement timeout configured (DB-006); financial records survive account and hotel deletion (DB-004). Backups and a restore drill remain (DB-005).

Baseline evidence: Alembic migrations apply cleanly and `alembic check` passes in CI, FKs everywhere, money stored as integers. Loses points for the test suite able to drop any DB (DB-001), no backup/restore plan (DB-005), 18 unindexed FKs (DB-002), one CHECK constraint in 28 tables (DB-003).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| DB-001 | Running the test suite against a non-test database drops all its tables | High | Yes | Confirmed | Small | Resolved (#35) |
| DB-002 | Foreign keys without indexes | Medium | No | Confirmed | Small | Resolved (#61) |
| DB-003 | Business rules exist only in Pydantic, not in the database | Medium | No | Confirmed | Small | Open |
| DB-004 | Deleting a user cascades away payments and bookings (financial records) | Medium | No | Confirmed | Small | Resolved (#76) |
| DB-005 | Backup, restore and retention not defined | High | Yes | Confirmed | Medium | Open |
| DB-006 | Default connection pool sizing, no statement timeout for normal queries | Low | No | Confirmed | Small | Resolved (#62) |

## Findings

### DB-001 — Running the test suite against a non-test database drops all its tables

| Field | Value |
|---|---|
| Issue ID | DB-001 |
| Category | Database |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#35) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 1 |

- **Location:** tests/conftest.py:9 (`os.environ.setdefault("DATABASE_URL", ...)`), :29-39 (`drop_all` at start and end)
- **Current behavior:** If DATABASE_URL is already set in the shell (e.g. inside a production container or a developer shell pointing at staging), pytest uses it and drops every table.
- **Expected behavior:** Tests refuse to run unless the database name ends with `_test` (or a dedicated TEST_DATABASE_URL is used).
- **Evidence:** setdefault keeps an existing value; the session fixture calls Base.metadata.drop_all.
- **Reproduction steps:** Do NOT reproduce against real data. Code review only.
- **Root cause:** Convenience default.
- **Impact:** Total data loss from one mistaken `pytest`.
- **Recommended fix:** Use TEST_DATABASE_URL; assert the database name ends with _test before dropping.
- **Acceptance criteria:** pytest aborts with a clear message when pointed at a non-test DB.
- **Verification method:** Unit test for the guard.

#### Resolution (Phase 1, verified 2026-11-30 on main 02f4f1d)

- **Pull request(s):** #35
- **What changed:** Tests take the database from `TEST_DATABASE_URL` (default local egyptora_test) and overwrite DATABASE_URL and READONLY_DATABASE_URL. The run stops while loading conftest unless the name ends with `_test`, and checks `current_database()` again right before the first DROP. CI passes TEST_DATABASE_URL.
- **Verification:** tests/test_db_guard.py; full suite run with DATABASE_URL exported to the dev database (dev data untouched); integration run: pytest with TEST_DATABASE_URL pointing at a scratch production database refused, its data intact.
- **Remaining risk:** The guard trusts the naming convention: a real database named *_test would not be protected.

### DB-002 — Foreign keys without indexes

| Field | Value |
|---|---|
| Issue ID | DB-002 |
| Category | Database |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#61) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 4 |

- **Location:** Measured on the migrated schema: bookings.hotel_id, bookings.offer_id, trip_days.offer_id, trip_days.city_id, trip_items.place_id, reviews.trip_id, scans.place_id, price_alerts.offer_id, trip_changes.message_id, place_interests.interest_id, trip_cities.city_id, trip_interests.interest_id, trip_template_cities.city_id, trip_template_interests.interest_id, companies.approved_by, nl_queries.reviewed_by, training_examples.added_by, training_examples.source_query_id
- **Current behavior:** Joins and ON DELETE actions on these columns scan whole tables (e.g. dashboard counts on trip_days.offer_id, deleting an offer).
- **Expected behavior:** Indexes on foreign keys used in joins/filters or cascades.
- **Evidence:** pg_constraint/pg_index query run during the audit listed the 18 columns above.
- **Reproduction steps:** Query in 19_AUDIT_COVERAGE.md.
- **Root cause:** Indexes were added only where obvious.
- **Impact:** Slow queries and lock contention as data grows.
- **Recommended fix:** Add a migration with indexes for the hot ones (trip_days.offer_id, bookings.offer_id/hotel_id, trip_items.place_id, reviews.trip_id, scans.place_id, price_alerts.offer_id).
- **Acceptance criteria:** EXPLAIN of the dashboard and booking queries uses indexes.
- **Verification method:** Migration test + EXPLAIN check.

#### Resolution (Phase 4, verified 2026-12-13 on main 93856ce)

- **Pull request(s):** #61
- **What changed:** Migration 0018 adds an index on each of the 19 foreign keys that had none; the models declare them so alembic check agrees. A test fails if a foreign key without an index appears.
- **Verification:** tests/test_db_indexes.py (none missing; the hot queries use their index with sequential scans turned off). Integration run: 0 foreign keys without an index on the scratch live database.
- **Remaining risk:** None found.


### DB-003 — Business rules exist only in Pydantic, not in the database

| Field | Value |
|---|---|
| Issue ID | DB-003 |
| Category | Database |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** migrations/versions/* (only CHECK is reviews.rating 1..5)
- **Current behavior:** No CHECK constraints for prices > 0, nights/rooms/guests ranges, valid_from <= valid_to, total_price = price × nights × rooms, payment amount > 0, or allowed status transitions.
- **Expected behavior:** Critical money/date invariants enforced in the database too.
- **Evidence:** Audit query on pg_constraint found one CHECK (ck_review_rating).
- **Reproduction steps:** Insert an offer with price 0 directly in SQL — accepted.
- **Root cause:** Validation centralised in schemas only.
- **Impact:** Bad data from scripts, CSV import bugs or future endpoints.
- **Recommended fix:** Add CHECK constraints for money and date ranges in a migration.
- **Acceptance criteria:** Invalid rows rejected by the DB.
- **Verification method:** Migration tests.

### DB-004 — Deleting a user cascades away payments and bookings (financial records)

| Field | Value |
|---|---|
| Issue ID | DB-004 |
| Category | Database |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#76) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | PRIV-002 |
| Remediation phase | 6 |

- **Location:** app/modules/payments/models.py:16-17, app/modules/bookings/models.py:25 (`ondelete="CASCADE"`)
- **Current behavior:** Removing a user row deletes their bookings and payments, which may need to be retained for accounting/tax.
- **Expected behavior:** Financial records retained (anonymise the user instead of deleting rows).
- **Evidence:** Foreign-key definitions.
- **Reproduction steps:** DELETE FROM users WHERE id = <traveler with payments> (test DB only).
- **Root cause:** Cascade chosen for simplicity.
- **Impact:** Loss of legally required records once account deletion exists (PRIV-002).
- **Recommended fix:** Use RESTRICT/SET NULL on payments and bookings; implement anonymisation.
- **Acceptance criteria:** Deleting/anonymising a user keeps payments with no personal data.
- **Verification method:** Migration + test.

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #76
- **What changed:** bookings.user_id and payments.user_id are nullable with ON DELETE SET NULL; bookings.hotel_id, bookings.company_id and payments.booking_id are RESTRICT (migration 0022). anonymise_traveler() removes the guest name, phone, note and account link from a traveler's bookings and payments before the account goes (PRIV-002). Deleting a hotel with bookings is a 409 instead of erasing them.
- **Verification:** tests/test_financial_records.py (a paid booking with a note: the traveler anonymised and deleted, the booking and payment stay without personal data and still show to the admin and the company; a hotel with bookings 409, without bookings deleted). Integration run: the five foreign keys report SET NULL / RESTRICT on the scratch database.
- **Remaining risk:** None found.


### DB-005 — Backup, restore and retention not defined

| Field | Value |
|---|---|
| Issue ID | DB-005 |
| Category | Database |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | AWS-002 |
| Remediation phase | 8 |

- **Location:** docker-compose.yml (local volume only); no runbook in README.md/CONTRIBUTING.md
- **Current behavior:** There is no documented backup policy, restore test, PITR target or retention for any table (nl_queries, chat, scans grow forever).
- **Expected behavior:** RDS automated backups + PITR, tested restore runbook, retention rules per table.
- **Evidence:** No backup/retention references in the repository.
- **Reproduction steps:** Search README/CONTRIBUTING — nothing.
- **Root cause:** Out of scope so far.
- **Impact:** Unrecoverable data loss; unbounded growth.
- **Recommended fix:** Define RPO/RTO, enable RDS backups (AWS-002), write and rehearse a restore runbook, add retention jobs.
- **Acceptance criteria:** Restore rehearsed in staging; retention jobs running.
- **Verification method:** Staging restore drill.

### DB-006 — Default connection pool sizing, no statement timeout for normal queries

| Field | Value |
|---|---|
| Issue ID | DB-006 |
| Category | Database |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#62) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | PERF-005 |
| Remediation phase | 4 |

- **Location:** app/core/database.py:14; app/modules/ai_quality/service.py:66-67 (second engine)
- **Current behavior:** Each worker gets SQLAlchemy defaults (pool 5 + overflow 10) plus a second pool for AI SQL; RAG refresh opens another session per chat request. No global statement_timeout.
- **Expected behavior:** Pool size derived from workers × instances within RDS max_connections; statement timeout for API queries.
- **Evidence:** create_engine(settings.database_url, pool_pre_ping=True).
- **Reproduction steps:** Code review.
- **Root cause:** Defaults.
- **Impact:** Connection exhaustion when scaling horizontally (PERF-005).
- **Recommended fix:** Configure pool via settings; consider RDS Proxy; set statement_timeout per role.
- **Acceptance criteria:** Documented connection budget; timeouts applied.
- **Verification method:** Load test at target concurrency.

#### Resolution (Phase 4, verified 2026-12-13 on main 93856ce)

- **Pull request(s):** #62
- **What changed:** engine_options(): pool from DB_POOL_SIZE / DB_MAX_OVERFLOW (5 + 5 per worker), DB_POOL_TIMEOUT_SECONDS (10), DB_STATEMENT_TIMEOUT_MS (15 s) on every connection, pre-ping and 30-minute recycle; the read-only search engine has 2 + 2. The README has the connection budget (instances × workers × 14 under max_connections).
- **Verification:** tests/test_db_pool.py (pool follows settings, statement_timeout 15s on API connections, a 2 s sleep under a 200 ms timeout is cancelled). Integration run: an API connection reports 15s, pool 5 + 5.
- **Remaining risk:** RDS Proxy is suggested, not set up (Phase 8).
