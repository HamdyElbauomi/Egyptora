# 09 — Testing Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: `tests/` (27 files, 115 test functions, 125 test cases with parametrisation), `frontend/src/**/*.test.ts(x)` (7 files, 16 tests), CI.

Measured: `pytest --cov=app` → 125 passed, 93% line coverage (5,295 statements, 394 missed).

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 3 | 2 | 0 | 5 | 1 | 0 | 1 |

**Category score after Phase 7: 82 / 100** (baseline 64). 561 backend tests, 96% coverage, with a 94% floor in CI; 21 frontend tests. Every migration is upgraded and downgraded in CI (DEV-003), and the images are started and smoke-tested in CI (DEV-001). The end-to-end script runs by hand per phase; no end-to-end or load tests in CI yet (QA-001).

Baseline evidence: 125 backend tests, 93% line coverage, 16 frontend unit tests, CI on every PR. Loses points for no end-to-end tests (QA-001), little security testing (QA-002), shared test DB (QA-003), no load tests (QA-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| QA-001 | No end-to-end tests in CI for the main journeys | Medium | Yes | Confirmed | Medium | Open |
| QA-002 | Security behaviour is largely untested | Medium | No | Confirmed | Medium | Open |
| QA-003 | Test isolation: one shared database for the whole session | Low | No | Confirmed | Medium | Open |
| QA-004 | No load or performance tests | Medium | No | Confirmed | Medium | Open |
| QA-005 | Coverage gaps in money and model code paths | Low | No | Confirmed | Small | Open |

## Findings

### QA-001 — No end-to-end tests in CI for the main journeys

| Field | Value |
|---|---|
| Issue ID | QA-001 |
| Category | Testing |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | None |
| Remediation phase | 8 |

- **Location:** .github/workflows/ci.yml (backend pytest + frontend unit tests only); frontend tests: 7 files / 16 tests
- **Current behavior:** Sign-up → plan → trip → chat → book → pay → company confirm and the admin flows are only checked manually (the audit ran them in a browser).
- **Expected behavior:** A Playwright suite for the critical journeys runs in CI against a seeded stack.
- **Evidence:** vitest run: 16 tests; no Playwright config in the repository.
- **Reproduction steps:** N/A
- **Root cause:** Not set up.
- **Impact:** Regressions in integrations (API ↔ UI) ship unnoticed.
- **Recommended fix:** Add Playwright with 6–8 journeys; run on PRs with docker-compose.
- **Acceptance criteria:** CI fails when a journey breaks.
- **Verification method:** The suite itself.

### QA-002 — Security behaviour is largely untested

| Field | Value |
|---|---|
| Issue ID | QA-002 |
| Category | Testing |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | SEC-* |
| Remediation phase | 9 |

- **Location:** tests/ (125 tests)
- **Current behavior:** Some ownership checks are tested (bookings 404 for other users), but there are no tests for: forged/expired tokens, role escalation, SQL-guard bypass corpus, upload content checks, rate limits, oversized inputs (BE-001).
- **Expected behavior:** A security test module per area.
- **Evidence:** Test list review (19_AUDIT_COVERAGE.md).
- **Reproduction steps:** N/A
- **Root cause:** Focus on features.
- **Impact:** Security regressions undetected.
- **Recommended fix:** Add tests alongside fixes for SEC-* and BE-001.
- **Acceptance criteria:** Each SEC fix ships with a failing-then-passing test.
- **Verification method:** pytest.

### QA-003 — Test isolation: one shared database for the whole session

| Field | Value |
|---|---|
| Issue ID | QA-003 |
| Category | Testing |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | DB-001 |
| Remediation phase | 9 |

- **Location:** tests/conftest.py:28-44
- **Current behavior:** Tests share data; global queries (e.g. offer of the week) depend on what other tests created, so tests use extreme values to stay deterministic.
- **Expected behavior:** Transaction rollback per test or truncation between modules.
- **Evidence:** Session-scoped fixture; landing test uses 950,000 EGP to win.
- **Reproduction steps:** Run a single test file vs the full suite.
- **Root cause:** Simplicity.
- **Impact:** Flaky or order-dependent tests as the suite grows.
- **Recommended fix:** Wrap each test in a SAVEPOINT/rollback fixture.
- **Acceptance criteria:** Tests pass in random order (pytest-randomly).
- **Verification method:** Run with random order.

### QA-004 — No load or performance tests

| Field | Value |
|---|---|
| Issue ID | QA-004 |
| Category | Testing |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | PERF-005 |
| Remediation phase | 8 |

- **Location:** Repository (no k6/Locust scripts)
- **Current behavior:** Only the ad-hoc local measurement from this audit exists.
- **Expected behavior:** Repeatable load tests for public pages, login, search and booking.
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not done.
- **Impact:** Unknown capacity (PERF-005).
- **Recommended fix:** Add k6 scripts; run in staging before launch.
- **Acceptance criteria:** Report stored per release.
- **Verification method:** The scripts.

### QA-005 — Coverage gaps in money and model code paths

| Field | Value |
|---|---|
| Issue ID | QA-005 |
| Category | Testing |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** pytest --cov: app/modules/payments/service.py 77%, app/ai/llm.py 62%, app/ai/chat_llm.py 63%, app/core/mailer.py 61%, app/modules/accounts/router.py 77%
- **Current behavior:** Overall coverage is 93%, but refund failures, LLM error handling, SMTP sending and password change are partly untested.
- **Expected behavior:** Every branch of payment settlement/refund tested.
- **Evidence:** Coverage report in 19_AUDIT_COVERAGE.md.
- **Reproduction steps:** pytest --cov=app
- **Root cause:** Mocks cover happy paths.
- **Impact:** Hidden bugs in rare but costly paths.
- **Recommended fix:** Add tests for the uncovered lines listed.
- **Acceptance criteria:** payments/service.py ≥ 95%.
- **Verification method:** Coverage gate in CI for payments/.
