# 14 — Privacy & Compliance Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-13 after Phase 5 at main 617befa · these documents change no application code.

Scope: personal data collected (names, emails, phones, company licences, photos, chat text, search questions, bookings, payments), third parties, user rights, retention. This is a technical review, not legal advice; a lawyer should review the policies.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 2 | 1 | 0 | 6 | 3 | 0 | 3 |

**Category score: 22 / 100.** Shared trips hide owner and budget; passwords hashed. No privacy policy/terms/consent (PRIV-001), no account deletion/export (PRIV-002), user content sent to free-tier third-party models without disclosure (PRIV-003), no retention (PRIV-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| PRIV-001 | No privacy policy, terms of service, cookie/consent or refund policy pages | High | Yes | Confirmed | Medium | Open |
| PRIV-002 | No account deletion or data export | High | Yes | Confirmed | Medium | Open |
| PRIV-003 | User content is sent to a third-party AI provider on free-tier models | High | Yes | Confirmed | Small | Open |
| PRIV-004 | No data retention rules | Medium | No | Confirmed | Medium | Open |
| PRIV-005 | Scan photos kept with EXIF metadata and reused for training without consent | Medium | No | Confirmed | Small | Open |
| PRIV-006 | Licences of bundled photos and AI-generated imagery not documented | Low | No | Could not verify | Small | Open |

## Findings

### PRIV-001 — No privacy policy, terms of service, cookie/consent or refund policy pages

| Field | Value |
|---|---|
| Issue ID | PRIV-001 |
| Category | Privacy & Compliance |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | None |
| Remediation phase | 6 |

- **Location:** frontend/src (no routes for /privacy, /terms); footer links
- **Current behavior:** The app collects names, emails, phones, photos, chat messages and payments without published policies or consent text at sign-up and checkout.
- **Expected behavior:** Privacy policy, terms, refund/cancellation policy reviewed by a lawyer, linked at sign-up, booking and footer; consent recorded.
- **Evidence:** Route list in App.tsx.
- **Reproduction steps:** Look for /privacy — 404 page.
- **Root cause:** Not written.
- **Impact:** Legal exposure (Egypt Personal Data Protection Law 151/2020, GDPR for EU visitors, card-scheme rules).
- **Recommended fix:** Draft policies with legal review; add pages and consent checkboxes; store consent version and time.
- **Acceptance criteria:** Pages live; consent stored per user.
- **Verification method:** Manual review.

### PRIV-002 — No account deletion or data export

| Field | Value |
|---|---|
| Issue ID | PRIV-002 |
| Category | Privacy & Compliance |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | DB-004 |
| Remediation phase | 6 |

- **Location:** app/modules/accounts/router.py (no delete/export endpoints)
- **Current behavior:** Users cannot delete their account or download their data (trips, chats, scans, bookings).
- **Expected behavior:** Self-service deletion (with anonymisation of financial records, DB-004) and export.
- **Evidence:** Route list.
- **Reproduction steps:** N/A
- **Root cause:** Not built.
- **Impact:** Non-compliance with data-subject rights.
- **Recommended fix:** Add DELETE /me (soft delete + anonymise + file deletion) and GET /me/export.
- **Acceptance criteria:** Deletion removes personal data and files; export returns a JSON archive.
- **Verification method:** API tests.

### PRIV-003 — User content is sent to a third-party AI provider on free-tier models

| Field | Value |
|---|---|
| Issue ID | PRIV-003 |
| Category | Privacy & Compliance |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | AI-001, PRIV-001 |
| Remediation phase | 6 |

- **Location:** app/core/config.py:33-41 (OpenRouter base URL, `:free` models); app/ai/llm.py; app/ai/recognizer.py (photos)
- **Current behavior:** Chat messages, search questions and scan photos are sent to OpenRouter and the model host. Free-tier endpoints may log or use prompts for training. Users are not told.
- **Expected behavior:** Providers chosen with a data-processing agreement and no-training terms; disclosure in the privacy policy; option to opt out.
- **Evidence:** Settings defaults.
- **Reproduction steps:** N/A
- **Root cause:** Prototype choice.
- **Impact:** Privacy and contractual risk; photos may include people.
- **Recommended fix:** Use a provider/route with no-logging guarantees (or Amazon Bedrock in-region); document sub-processors.
- **Acceptance criteria:** Provider terms reviewed; privacy policy lists them.
- **Verification method:** Legal review.

### PRIV-004 — No data retention rules

| Field | Value |
|---|---|
| Issue ID | PRIV-004 |
| Category | Privacy & Compliance |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | REL-005, DB-005 |
| Remediation phase | 6 |

- **Location:** Tables nl_queries, chat_messages, scans (photos), bookings/payments
- **Current behavior:** Everything is kept forever.
- **Expected behavior:** Retention per data type (e.g. search logs 90 days, scan photos 1 year unless used for training with consent).
- **Evidence:** No cleanup jobs.
- **Reproduction steps:** N/A
- **Root cause:** Not defined.
- **Impact:** Over-retention of personal data.
- **Recommended fix:** Define retention; implement jobs (REL-005).
- **Acceptance criteria:** Jobs delete/anonymise on schedule.
- **Verification method:** Job tests.

#### Phase 5 progress (2026-12-13, main 617befa) — still open

- **Pull request(s):** #70
- **What changed:** A daily clean-up job deletes stored hotel-search questions after NL_QUERY_RETENTION_DAYS (90) and finished background jobs after JOB_RETENTION_DAYS (14). Emails are wiped from the queue once sent (#71).
- **Why still open:** retention for accounts, bookings, chats, files and the audit trail is not defined yet (Phase 6).


### PRIV-005 — Scan photos kept with EXIF metadata and reused for training without consent

| Field | Value |
|---|---|
| Issue ID | PRIV-005 |
| Category | Privacy & Compliance |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-011 |
| Remediation phase | 6 |

- **Location:** app/core/storage.py (no EXIF stripping); app/modules/places/router_admin.py / ai_quality (scan → training images)
- **Current behavior:** Photos may contain GPS location and faces; admins can copy them into training data; travelers are not asked.
- **Expected behavior:** Strip EXIF on upload; ask consent before using a photo for training.
- **Evidence:** copy_file() used to move scans into place images.
- **Reproduction steps:** Upload a phone photo with GPS and download it from /uploads.
- **Root cause:** Not considered.
- **Impact:** Location leakage; consent issues.
- **Recommended fix:** Re-encode images (SEC-011); add a consent flag on scans.
- **Acceptance criteria:** Stored photos have no EXIF; training uses consented scans only.
- **Verification method:** Unit tests.

### PRIV-006 — Licences of bundled photos and AI-generated imagery not documented

| Field | Value |
|---|---|
| Issue ID | PRIV-006 |
| Category | Privacy & Compliance |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Could not verify |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 6 |

- **Location:** frontend/src/assets/photos/*.webp (20 images)
- **Current behavior:** The origin and licence of the bundled photos are not recorded in the repository.
- **Expected behavior:** A credits/licence file; only images the business may use commercially.
- **Evidence:** No LICENSE/credits file for assets.
- **Reproduction steps:** N/A
- **Root cause:** Imported from the design file.
- **Impact:** Copyright claims after launch.
- **Recommended fix:** Record source and licence for each image or replace them.
- **Acceptance criteria:** Credits file exists.
- **Verification method:** Manual review.
