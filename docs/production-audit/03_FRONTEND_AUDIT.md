# 03 — Frontend Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-14 after Phase 6 at main 41706e1 · these documents change no application code.

Scope: `frontend/` (React 19, Vite 8, TanStack Query, Tailwind 4, openapi-fetch), traveler, company portal and admin console.

What works well (evidence):
- `npm run typecheck`, `npm run lint` (oxlint `--deny-warnings`), 16 vitest tests and `npm run build` all pass; npm audit reports 0 vulnerabilities (prod and dev).
- The API client is generated from the backend OpenAPI schema (`frontend/src/api/schema.d.ts`), so request/response drift breaks the build.
- Refresh handling shares one in-flight refresh for concurrent 401s (`frontend/src/api/client.ts`).
- Layouts checked at 390 px and 1440 px during the audit; no horizontal overflow found on the screens visited.
- Accessibility (axe-core 4.10.2, WCAG 2 A/AA rules) found only colour-contrast violations; no missing labels, roles or landmarks were reported on the scanned pages.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 2 | 3 | 2 | 7 | 0 | 1 | 0 |

**Category score: 74 / 100.** TypeScript strict build, oxlint clean with --deny-warnings, typed API client, ErrorBoundary, native `<dialog>` modals, React 19 escaping. Loses points for WCAG contrast failures on every scanned page (FE-001), English only (FE-002), one 653 kB bundle (PERF-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| FE-001 | Text colour contrast below WCAG AA on several screens | Medium | No | Confirmed | Small | Open |
| FE-002 | English-only interface for an Egyptian/Arabic audience | Medium | No | Confirmed | Large | Open |
| FE-003 | API base URL is hard-wired to the same origin | Low | No | Confirmed | Small | Open |
| FE-004 | Sign-out in one tab is not reflected in other tabs | Low | No | Confirmed | Small | Resolved (#42) |
| FE-005 | Payment result page polls forever if the provider callback never arrives | Low | No | Confirmed | Small | Open |
| FE-006 | No share previews or basic SEO metadata | Improvement | No | Confirmed | Small | Open |
| FE-007 | Admin delete uses the browser confirm() dialog | Improvement | No | Confirmed | Small | Open |

## Findings

### FE-001 — Text colour contrast below WCAG AA on several screens

| Field | Value |
|---|---|
| Issue ID | FE-001 |
| Category | Frontend |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend/src/styles/index.css tokens: ink-4 #8a7e71 on card #fffcf7 (3.86:1); terracotta #b5552e on canvas #f6f1e8 (4.33:1); canvas text on terracotta buttons (4.33:1)
- **Current behavior:** axe-core (WCAG 2 A/AA) found color-contrast violations on every page scanned: landing 15, sign-in 4, plan 4, trip 7, hotels 2, bookings 2.
- **Expected behavior:** 4.5:1 for normal text, 3:1 for large text.
- **Evidence:** axe-core 4.10.2 run during the audit (19_AUDIT_COVERAGE.md).
- **Reproduction steps:** Run the axe script on any page.
- **Root cause:** Palette tuned visually.
- **Impact:** Hard to read for low-vision users; accessibility compliance risk.
- **Recommended fix:** Darken ink-4 and terracotta text tokens slightly (e.g. terracotta-strong for text), keep the visual style.
- **Acceptance criteria:** axe reports 0 contrast violations on key pages.
- **Verification method:** Automated axe check in CI on built pages.

### FE-002 — English-only interface for an Egyptian/Arabic audience

| Field | Value |
|---|---|
| Issue ID | FE-002 |
| Category | Frontend |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Large |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend/index.html (`lang="en"`, no dir switching); no i18n library; users.language is stored but unused by the UI
- **Current behavior:** All screens are English. Arabic input works in chat/search, but the UI cannot be shown in Arabic/RTL.
- **Expected behavior:** Product decision: at least Arabic + English with RTL support if Egyptian travelers are a target.
- **Evidence:** No translation files in frontend/src.
- **Reproduction steps:** Switch the account language — UI does not change.
- **Root cause:** Not in scope yet.
- **Impact:** Smaller reachable market; accessibility of content.
- **Recommended fix:** Add an i18n layer and RTL-aware Tailwind utilities; start with traveler screens.
- **Acceptance criteria:** Traveler flow fully usable in Arabic RTL.
- **Verification method:** Visual review + e2e in both languages.

### FE-003 — API base URL is hard-wired to the same origin

| Field | Value |
|---|---|
| Issue ID | FE-003 |
| Category | Frontend |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | AWS-003 |
| Remediation phase | 8 |

- **Location:** frontend/src/api/client.ts:7 (`baseUrl: ''`); frontend/vite.config.ts (dev proxy only)
- **Current behavior:** The production build calls `/api/...` on the page's own origin. Hosting the SPA on S3/CloudFront requires routing /api and /uploads to the API at the edge.
- **Expected behavior:** Either a documented same-origin routing (CloudFront behaviours) or a VITE_API_BASE_URL setting.
- **Evidence:** createClient({ baseUrl: '' }).
- **Reproduction steps:** Serve dist/ from a static server without a proxy: API calls 404.
- **Root cause:** Dev-proxy convenience.
- **Impact:** Broken production build if hosting differs.
- **Recommended fix:** Add VITE_API_BASE_URL (default '') and document CloudFront behaviours (AWS-003).
- **Acceptance criteria:** Build works behind the planned hosting.
- **Verification method:** Staging smoke test.

### FE-004 — Sign-out in one tab is not reflected in other tabs

| Field | Value |
|---|---|
| Issue ID | FE-004 |
| Category | Frontend |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#42) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend/src/auth/tokens.ts:10-47 (in-memory cache, no `storage` event listener)
- **Current behavior:** After signing out (or in) in one tab, other tabs keep the old session until they reload.
- **Expected behavior:** Tabs stay in sync.
- **Evidence:** No storage event handler.
- **Reproduction steps:** Open two tabs, sign out in one, act in the other.
- **Root cause:** Not handled.
- **Impact:** Confusing state; actions as the previous user until reload.
- **Recommended fix:** Listen to `storage` events and update the in-memory session.
- **Acceptance criteria:** Other tabs update within a second.
- **Verification method:** Manual/e2e.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #42
- **What changed:** Fixed with SEC-007: tabs share one session through the browser `storage` event, so signing in, out or refreshing in one tab applies to the others at once, and a tab never keeps a refresh token another tab has replaced.
- **Verification:** frontend src/auth/tokens.test.ts; browser check with two tabs: the second tab signed in from the first, "Sign out on all devices" signed out both.
- **Remaining risk:** None found.


### FE-005 — Payment result page polls forever if the provider callback never arrives

| Field | Value |
|---|---|
| Issue ID | FE-005 |
| Category | Frontend |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | BE-009 |
| Remediation phase | 9 |

- **Location:** frontend/src/api/bookings.ts (`usePayment` refetchInterval 3 s while pending and provider != fake); frontend/src/features/bookings/PayPage.tsx
- **Current behavior:** With Paymob, the page polls every 3 s indefinitely if the callback is lost.
- **Expected behavior:** Stop after a few minutes and show 'still processing, we'll email you' with a link to the booking.
- **Evidence:** refetchInterval returns 3000 while pending.
- **Reproduction steps:** Block the callback in staging and open /pay/<id>.
- **Root cause:** Happy-path design.
- **Impact:** Battery/network waste; unclear state for the traveler.
- **Recommended fix:** Cap polling time; add a provider status re-check endpoint.
- **Acceptance criteria:** Polling stops with a clear message.
- **Verification method:** Component test.

### FE-006 — No share previews or basic SEO metadata

| Field | Value |
|---|---|
| Issue ID | FE-006 |
| Category | Frontend |
| Severity | Improvement |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend/index.html (title only)
- **Current behavior:** Shared trip links and the landing page have no description/Open Graph tags; previews in WhatsApp/Facebook are bare.
- **Expected behavior:** Meta description and OG tags (static for the landing page; per-trip via an edge function if needed).
- **Evidence:** index.html head.
- **Reproduction steps:** Paste a /shared/ link into a chat app.
- **Root cause:** Not prioritised.
- **Impact:** Lower conversion from shared links.
- **Recommended fix:** Add static OG tags; consider pre-rendering /shared/*.
- **Acceptance criteria:** Link previews show title/image.
- **Verification method:** Manual check.

### FE-007 — Admin delete uses the browser confirm() dialog

| Field | Value |
|---|---|
| Issue ID | FE-007 |
| Category | Frontend |
| Severity | Improvement |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend/src/features/admin/ReadyTripsPage.tsx:84 (`window.confirm`)
- **Current behavior:** Inconsistent with the app's dialogs and not styleable.
- **Expected behavior:** Use the existing ConfirmDialog.
- **Evidence:** window.confirm call.
- **Reproduction steps:** Delete a ready-made trip.
- **Root cause:** Quick implementation.
- **Impact:** Minor UX.
- **Recommended fix:** Swap for ConfirmDialog.
- **Acceptance criteria:** Consistent dialog.
- **Verification method:** Manual.
