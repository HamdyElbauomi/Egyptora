# 14 — Privacy & Compliance Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: personal data collected (names, emails, phones, company licences, photos, chat text, search questions, bookings, payments), third parties, user rights, retention. This is a technical review, not legal advice; a lawyer should review the policies.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 2 | 1 | 0 | 6 | 3 | 5 | 1 |

**Category score after Phase 6: 70 / 100** (baseline 22). Policies with recorded consent (PRIV-001, drafts pending legal review), data export and account deletion (PRIV-002), retention periods applied daily (PRIV-004), no EXIF/GPS and training only with consent (PRIV-005), image credits (PRIV-006), AI providers disclosed with an off switch (PRIV-003, app side). Loses points until a lawyer approves the texts, the AI provider's terms are reviewed and the photo sources are confirmed.

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| PRIV-001 | No privacy policy, terms of service, cookie/consent or refund policy pages | High | Yes | Confirmed | Medium | Resolved (#79) |
| PRIV-002 | No account deletion or data export | High | Yes | Confirmed | Medium | Resolved (#77) |
| PRIV-003 | User content is sent to a third-party AI provider on free-tier models | High | Yes | Confirmed | Small | Open (disclosure and opt-out in #80; provider terms review when the production model is chosen) |
| PRIV-004 | No data retention rules | Medium | No | Confirmed | Medium | Resolved (#70, #82) |
| PRIV-005 | Scan photos kept with EXIF metadata and reused for training without consent | Medium | No | Confirmed | Small | Resolved (#81) |
| PRIV-006 | Licences of bundled photos and AI-generated imagery not documented | Low | No | Could not verify | Small | Resolved (#84) |

## Findings

### PRIV-001 — No privacy policy, terms of service, cookie/consent or refund policy pages

| Field | Value |
|---|---|
| Issue ID | PRIV-001 |
| Category | Privacy & Compliance |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#79) |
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

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #79
- **What changed:** Privacy policy, terms of service and booking/refund policy pages (/privacy, /terms, /refunds), marked as drafts pending a lawyer's review, contact egyptora1@gmail.com (owner input), linked from the footer, sign-up, company sign-up, the booking dialog and Account & privacy. The privacy policy covers what is kept and why, who sees it (the company booked, the AI providers, Paymob, AWS, email, Sentry), cookies (none for tracking), the retention periods, rights under Egypt's Law 151 of 2020, age and changes. Consent is stored per user in `consents` (migration 0023): sign-up (traveler and company) requires accept_terms (version stored); each booking request requires the booking policy (version and booking id). GET /me needs_terms + POST /me/consents ask again when the version changes, with a banner in the app.
- **Verification:** tests/test_consent.py (sign-up without/false/true, a new version asked again, company sign-up, booking consent with the booking id, consents in the export). Browser: privacy page, required sign-up box, the banner for a seeded user gone after "I accept". Integration run: sign-up without the box 422; consents stored with the version; an admin made by create_admin is asked and accepts; 4 booking consents with booking ids on the demo server.
- **Remaining risk:** The texts are drafts: a lawyer must review them before launch (release checklist), and both versions must be bumped together when they change (README).


### PRIV-002 — No account deletion or data export

| Field | Value |
|---|---|
| Issue ID | PRIV-002 |
| Category | Privacy & Compliance |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#77) |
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

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #77
- **What changed:** GET /me/export: one JSON file (profile, trips with days, items, chats and proposed changes, scans as signed links, bookings, payments, reviews, searches, signed-in devices, consents), no secrets. DELETE /me with the password (owner decision: immediate): 409 while a paid stay is ahead, 403 for company and admin accounts (closed by Egyptora on request); open bookings are cancelled and the company told; bookings and payments stay anonymised (DB-004); trips, chats, share links, scans and their files, reviews (trust recomputed), searches, queued emails, sessions and the account are deleted; an audit row records it. Account & privacy page with "Download my data" and "Delete my account".
- **Verification:** tests/test_account_privacy.py (export contents without secrets or another user's data; a full deletion checked table by table and on disk; 409 with a paid stay ahead; 403 for company and admin). Browser: the download and the deletion. Integration run: export is an attachment with every section; wrong password 400, right one 204; afterwards /me 401, no user, trip, scan or consent rows, the scan file deleted; an admin gets 403; on the demo server a traveler with a paid stay ahead gets 409 naming the booking.
- **Remaining risk:** Company and admin accounts are closed by hand on request (documented in the privacy policy).


### PRIV-003 — User content is sent to a third-party AI provider on free-tier models

| Field | Value |
|---|---|
| Issue ID | PRIV-003 |
| Category | Privacy & Compliance |
| Severity | High |
| Release blocker | Yes |
| Status | Open (disclosure and opt-out in #80; provider terms review when the production model is chosen) |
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

#### Phase 6 progress (2026-12-14, main 41706e1) — still open

- **Pull request(s):** #80
- **What changed:** Owner decision: disclosure plus an opt-out. The privacy policy (#79) names the AI providers (OpenRouter and the model companies it routes to; NVIDIA planned), what is sent and that names and emails are not; a note next to every AI feature says what is sent. users.ai_enabled (migration 0024) and an AI switch in Account & privacy: with it off, the model client refuses every call in that user's requests, so nothing is sent and each feature answers with its rules.
- **Verification:** tests/test_ai_switch.py (a question reaches the fake model with the AI on, nothing is sent with it off while the rules answer, another account's request still uses the model). Browser: the switch and the notes. Integration run: the switch flips; with it off the demo hotel search answers 200 from the rules.
- **Why still open:** the acceptance criterion also asks that the provider's terms be reviewed (a no-logging, no-training route or Amazon Bedrock in-region, with a data-processing agreement). That waits for the production model choice (the NVIDIA key is pending): owner and legal task before launch.


### PRIV-004 — No data retention rules

| Field | Value |
|---|---|
| Issue ID | PRIV-004 |
| Category | Privacy & Compliance |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#70, #82) |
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

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #82 (and #70)
- **What changed:** Owner decision, stated in the privacy policy: chats 1 year, scan photos 1 year unless allowed for training, searches 90 days, bookings and payments 5 years after the stay, the audit trail 2 years, unconfirmed traveler accounts 30 days, expired sessions 30 days. app/core/retention.py applies them from the daily clean-up job (REL-005); each period is a RETENTION_* setting. The audit trigger allows deleting rows older than 2 years (migration 0026).
- **Verification:** tests/test_retention.py (each kind past and within its period, scan files deleted, training scans kept, unconfirmed accounts older and newer than 30 days, a young audit row still protected). Integration run: the daily job ran on the live database and logged its retention line.
- **Remaining risk:** None found.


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
| Status | Resolved (#81) |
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

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #81
- **What changed:** Every uploaded image is decoded and saved again (SEC-011): EXIF and GPS, camera details and anything appended are dropped, orientation kept. The recognizer gets the cleaned photo, so no location reaches the AI provider either. Owner decision: training only with opt-in. scans.training_ok (migration 0025, off for existing scans); the scan page has an opt-in box, off by default; the admin can copy a scan into training images only when it is set (409 otherwise). scripts/clean_uploads.py cleans photos stored before.
- **Verification:** tests/test_upload_checks.py (a photo with GPS and camera EXIF and a hidden payload is stored without them; training 409 without consent, automatic with it; the clean-up script). Integration run: the stored scan has no EXIF, no camera text and no trailing bytes; 0 of 3 live scans allowed for training.
- **Remaining risk:** Run scripts.clean_uploads once on the server after deploying.


### PRIV-006 — Licences of bundled photos and AI-generated imagery not documented

| Field | Value |
|---|---|
| Issue ID | PRIV-006 |
| Category | Privacy & Compliance |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#84) |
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

#### Resolution (Phase 6, verified 2026-12-14 on main 41706e1)

- **Pull request(s):** #84
- **What changed:** frontend/src/assets/photos/CREDITS.md lists every bundled photo (size, where it is used, source, licence), the logo and the icons. The owner wasn't sure of the sources, so each is marked "to confirm" before launch; the four hotel photos must not pass for a real hotel. tests/test_image_credits.py fails when a photo isn't listed.
- **Verification:** tests/test_image_credits.py. Integration run: 20 entries.
- **Remaining risk:** Confirming each source and licence (or replacing the image) is an owner task before launch (release checklist).

