# 12 — Code Quality Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main 02f4f1d · these documents change no application code.

Scope: structure, linting, typing, duplication, dependency hygiene. Backend ≈ 10,800 lines of Python in `app/`, frontend ≈ 21,600 lines of TypeScript/TSX in `frontend/src` (including the generated API schema).

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 1 | 3 | 0 | 4 | 0 | 0 | 0 |

**Category score: 82 / 100.** ruff check and ruff format clean on 161 files, oxlint and tsc clean, docstrings explain why/then on every route, small modules. Minor duplication (CQ-003), unpinned Python dependencies (CQ-002), dead settings (CQ-001).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| CQ-001 | `environment` setting and other dead configuration | Low | No | Confirmed | Small | Open |
| CQ-002 | Dependencies are unpinned | Medium | No | Confirmed | Small | Open |
| CQ-003 | Repeated label maps and formatting logic in the frontend | Low | No | Confirmed | Small | Open |
| CQ-004 | Placeholder photos chosen by name heuristics | Low | No | Confirmed | Small | Open |

## Findings

### CQ-001 — `environment` setting and other dead configuration

| Field | Value |
|---|---|
| Issue ID | CQ-001 |
| Category | Code Quality |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 7 |

- **Location:** app/core/config.py:15 (`environment` unused); app/core/deps.py `not_implemented()` helper
- **Current behavior:** Settings and helpers exist that nothing uses, suggesting behaviour that does not exist.
- **Expected behavior:** Every setting has an effect (SEC-002 will use environment).
- **Evidence:** grep results.
- **Reproduction steps:** N/A
- **Root cause:** Leftovers.
- **Impact:** Misleading configuration.
- **Recommended fix:** Use or remove.
- **Acceptance criteria:** No unused settings/helpers.
- **Verification method:** Lint for unused code (vulture) optional.

### CQ-002 — Dependencies are unpinned

| Field | Value |
|---|---|
| Issue ID | CQ-002 |
| Category | Code Quality |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | DEV-001 |
| Remediation phase | 7 |

- **Location:** requirements.txt (only `>=` bounds); no lock file for Python
- **Current behavior:** Every install can pull newer major versions (FastAPI, SQLAlchemy, Starlette); builds are not reproducible.
- **Expected behavior:** Pinned, hashed lock file for production images (frontend already has package-lock.json).
- **Evidence:** requirements.txt content.
- **Reproduction steps:** pip install today vs next month gives different versions.
- **Root cause:** Simplicity.
- **Impact:** Surprise breakages; supply-chain exposure.
- **Recommended fix:** Use pip-tools/uv to compile requirements.lock with hashes; Dependabot for updates.
- **Acceptance criteria:** Production image built from the lock file.
- **Verification method:** CI uses the lock file.

### CQ-003 — Repeated label maps and formatting logic in the frontend

| Field | Value |
|---|---|
| Issue ID | CQ-003 |
| Category | Code Quality |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend/src: `const BOARD` label map defined in 7 files (features/trips/TripView.tsx, hotels/HotelPage.tsx, bookings/BookingPage.tsx, company/BookingsPage.tsx, company/OfferFormPage.tsx, companies/CompanyPage.tsx, welcome/WelcomePage.tsx); photo heuristics in lib/photos.ts
- **Current behavior:** The same constants are defined in several files.
- **Expected behavior:** One shared module for labels.
- **Evidence:** grep 'const BOARD' in frontend/src.
- **Reproduction steps:** N/A
- **Root cause:** Fast iteration.
- **Impact:** Inconsistencies when a label changes.
- **Recommended fix:** Move to lib/labels.ts.
- **Acceptance criteria:** Single definition.
- **Verification method:** Typecheck.

### CQ-004 — Placeholder photos chosen by name heuristics

| Field | Value |
|---|---|
| Issue ID | CQ-004 |
| Category | Code Quality |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | PRIV-006 |
| Remediation phase | 9 |

- **Location:** frontend/src/lib/photos.ts
- **Current behavior:** Cities, hotels and places without an image get a bundled photo picked by regex or id modulo; the same photo can represent different hotels.
- **Expected behavior:** Real images per hotel/place from the admin, with a neutral placeholder otherwise.
- **Evidence:** hotelPhoto(id) uses a small fixed set.
- **Reproduction steps:** Open several hotels without images.
- **Root cause:** Design mock-up stage.
- **Impact:** Misleading visuals in a commercial product.
- **Recommended fix:** Require images in admin for published hotels/places; neutral placeholder.
- **Acceptance criteria:** No misleading stock photos in production data.
- **Verification method:** Manual review.
