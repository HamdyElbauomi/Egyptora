# 26 — Phase 6 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-14 after Phase 6 at main 41706e1 · these documents change no application code.

## Verdict

**Phase 6 is complete in the app.** Eight of its nine issues are resolved and verified: DB-004, PRIV-002, PRIV-001, SEC-011, PRIV-005, PRIV-004, SEC-016 and PRIV-006. That includes two of its three release blockers (PRIV-001, PRIV-002).

PRIV-003 has the disclosure and an AI off switch. Its acceptance criterion also asks for a review of the AI provider's terms, which waits for the production model choice (the NVIDIA key is pending). It stays open with the other launch gates.

Every backend and frontend check passes on main (41706e1). The integration run with Phases 1–6 together is clean. The re-audit found two problems, both fixed before the phase ended: a vulnerable Pillow version (#85) and a keyword bug behind a flaky test (#78). No regression in Phases 1–5. The overall recommendation is still **NOT READY**: 14 open release blockers in Phases 7–8 (delivery pipeline, AWS, backups, end-to-end tests), plus the OBS-002 drill and the PRIV-003 provider review.

Owner decisions (2026-12-13):
- **Contact:** egyptora1@gmail.com. The texts are drafts until a lawyer reviews them.
- **Account deletion:** immediate, refused while a paid stay is ahead.
- **Scan photos:** used for training only with opt-in.
- **Retention:**

  | Data | Kept |
  |---|---|
  | Chats | 1 year |
  | Scans | 1 year (unless allowed for training) |
  | Searches | 90 days |
  | Bookings and payments | 5 years |
  | Audit trail | 2 years |
  | Unconfirmed accounts | 30 days |
- **AI:** disclosure plus an opt-out.
- **Share links:** notes hidden by default, optional expiry.
- **Photo sources:** "mixed / not sure", so each one is marked to confirm.

Phase 7 has not started.

## Timeline

Merged on 2026-12-13 and 2026-12-14 (UTC).

| Step | PR |
|---|---|
| DB-004 bookings and payments kept (anonymised) when accounts go; hotels with bookings can't be deleted | #76 |
| PRIV-002 data export and account deletion | #77 |
| Chat rules: English keywords must start a word (flaky test fix, found during #77) | #78 |
| PRIV-001 privacy policy, terms, refund policy; consent stored by version | #79 |
| PRIV-003 AI disclosure next to each feature; AI off switch | #80 |
| SEC-011 / PRIV-005 content-checked uploads, re-encoded images, training only with consent | #81 |
| PRIV-004 retention periods in the daily job | #82 |
| SEC-016 share links without private notes; optional expiry | #83 |
| PRIV-006 image credits | #84 |
| Pillow 13 (pip-audit, found by the re-audit) | #85 |
| Re-audit, integration run repeated, documents updated | #28 (docs) |

## Checks on main 41706e1

| Check | Result |
|---|---|
| Backend tests | 555 passed (529 after Phase 5); coverage 96% |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | No new upgrade operations; head is 0027; an empty database upgrades to head |
| pip-audit (requirements.txt, requirements-dev.txt) | No known vulnerabilities, after Pillow 13 (#85) |
| Frontend lint, typecheck, unit tests, build | Pass; 21 tests; JS chunk 699.28 kB |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #76–#85 | `test` and `frontend` passed on every PR. #77 failed once on a flaky chat test; the fix is #78 |

New migrations: 0022 (financial-record foreign keys), 0023 (consents), 0024 (users.ai_enabled), 0025 (scans.training_ok), 0026 (audit retention), 0027 (share-link settings). On a development machine: `alembic upgrade head`. On the server, once: `python -m scripts.clean_uploads`.

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| DB-004 | #76 | Deleting/anonymising a user keeps payments with no personal data. | Met | tests/test_financial_records.py (a paid booking with a note: the traveler anonymised and deleted, the booking and payment stay without personal data and still show to the admin and the company; a hotel with bookings 409, without bookings deleted). Integration run: the five foreign keys report SET NULL / RESTRICT on the scratch database. |
| PRIV-002 | #77 | Deletion removes personal data and files; export returns a JSON archive. | Met | tests/test_account_privacy.py (export contents without secrets or another user's data; a full deletion checked table by table and on disk; 409 with a paid stay ahead; 403 for company and admin). Browser: the download and the deletion. Integration run: export is an attachment with every section; wrong password 400, right one 204; afterwards /me 401, no user, trip, scan or consent rows, the scan file deleted; an admin gets 403; on the demo server a traveler with a paid stay ahead gets 409 naming the booking. |
| PRIV-001 | #79 | Pages live; consent stored per user. | Met (texts pending legal review) | tests/test_consent.py (sign-up without/false/true, a new version asked again, company sign-up, booking consent with the booking id, consents in the export). Browser: privacy page, required sign-up box, the banner for a seeded user gone after "I accept". Integration run: sign-up without the box 422; consents stored with the version; an admin made by create_admin is asked and accepts; 4 booking consents with booking ids on the demo server. |
| PRIV-003 | #80 | Provider terms reviewed; privacy policy lists them. | Partly: the privacy policy lists the providers; the terms review waits for the production model | tests/test_ai_switch.py (a question reaches the fake model with the AI on, nothing is sent with it off while the rules answer, another account's request still uses the model). Browser: the switch and the notes. Integration run: the switch flips; with it off the demo hotel search answers 200 from the rules. |
| SEC-011 | #81 | Mismatched uploads rejected; stored images have no EXIF. | Met | tests/test_upload_checks.py (a script as a JPEG, a PNG as a JPEG and a broken JPEG are 400; huge images refused). Integration run: a PNG sent as a JPEG gives 400. |
| PRIV-005 | #81 | Stored photos have no EXIF; training uses consented scans only. | Met | tests/test_upload_checks.py (a photo with GPS and camera EXIF and a hidden payload is stored without them; training 409 without consent, automatic with it; the clean-up script). Integration run: the stored scan has no EXIF, no camera text and no trailing bytes; 0 of 3 live scans allowed for training. |
| PRIV-004 | #82 (and #70) | Jobs delete/anonymise on schedule. | Met | tests/test_retention.py (each kind past and within its period, scan files deleted, training scans kept, unconfirmed accounts older and newer than 30 days, a young audit row still protected). Integration run: the daily job ran on the live database and logged its retention line. |
| SEC-016 | #83 | UI text explains what is shared. | Met | tests/test_sharing.py (a note with a door code absent from the link and from a copy until included; the same token on re-share; an expired link 404 for view and copy). Integration run: a new link reports notes not included and an expiry 7 days ahead. |
| PRIV-006 | #84 | Credits file exists. | Met (sources to confirm) | tests/test_image_credits.py. Integration run: 20 entries. |

## Working together

The integration run from Phases 1–5, repeated with Phase 6 checks. Production settings, both servers on 2 workers, scratch databases migrated from empty. The script now sends `accept_terms` where sign-up and booking require it, and its scan photo is a real JPEG carrying GPS EXIF.

| Check (live server) | Result |
|---|---|
| Foreign keys: bookings/payments → user, hotel, company, booking | user SET NULL; hotel, company, booking RESTRICT |
| Sign-up without accepting the terms | 422 |
| Consents | terms 2026-12-13: 3 |
| Admin made by `create_admin`: needs_terms / after accepting | True / False |
| A PNG sent as a JPEG | 400 |
| Stored scan: EXIF entries / camera text / trailing marker | 0 / 0 / 0 |
| Scans allowed for training | 0 of 3 (off by default) |
| AI switch off / on | False / True |
| New share link: notes / expiry | not included / 7 days ahead |
| Export | attachment, with every section including consents |
| Delete: wrong password / right one | 400 / 204 |
| After deletion: /me, sign-in, rows left (user, trips, scans, consents) | 401, refused (429: the script's earlier wrong-password checks hit the sign-in limit), 0 0 0 0 |
| Scan file after deletion | deleted |
| Admin deletes their own account | 403 |
| Daily job: retention line | logged (nothing old enough on a fresh database) |
| Photo credits entries | 20 |
| Unhandled errors / responses with status 500 | 0 / 0 |

| Check (demo server) | Result |
|---|---|
| Booking consents with a booking id | 4 |
| Hotel search with the AI off | 200 (rules) |
| traveler1 deletes the account with paid booking #6 ahead | 409 "You have a paid stay still ahead (booking #6)…" |
| Unhandled errors / responses with status 500 | 0 / 0 |

Every Phase 1–5 check gave the same result as in the Phase 5 run.

## Regressions and gaps found during Phase 6

1. **Pillow 12.3.0 had a known vulnerability (fixed in #85).** `pip-audit` in the re-audit flagged it. Since #81 every upload is decoded with Pillow, so the requirement is now `pillow>=13,<14`.
2. **A flaky test exposed a real bug (fixed in #78).** CI failed once on #77 because a random test place name contained "add". The rule-based chat matched keywords as substrings, so "Who carved Temple One 3add9f?" was read as "add a place". The same happens with real names ("Haddad House"). English keywords must now start a word.
3. **After deleting the account the app asked to sign in (fixed in #77 before merging).** The page now reloads to the welcome page.
4. **Points checked where the fixes meet:**
   - Account deletion reuses the DB-004 anonymisation and the SEC-014 audit row.
   - The daily retention job deletes unconfirmed accounts through the same deletion.
   - The audit trigger allows only expired rows to be deleted.
   - The AI switch is read in the same per-request state as the request id.
   - The recognizer gets the cleaned photo, so no GPS reaches the AI provider.
   - The export includes consents.
   - Share copies also drop notes.

## Remaining risks and owner tasks before launch

- **Legal review** of the three texts. Bump `TERMS_VERSION` / `BOOKING_VERSION` (backend and frontend together) when they change.
- **PRIV-003:** choose the production AI provider and review its data terms (no logging or training of prompts, a data-processing agreement; Amazon Bedrock in-region is an option). Update the privacy policy if the provider changes.
- **PRIV-006:** confirm each photo's source and licence in `CREDITS.md`, or replace the image. Give hotels their real photos.
- **On the server, once:** run `python -m scripts.clean_uploads`. The worker must run for retention to happen.
- **Company and admin accounts** are closed by hand on request.

## Issue details

### DB-004 — Deleting a user cascades away payments and bookings (financial records)

- **Pull request(s):** #76
- **What changed:** bookings.user_id and payments.user_id are nullable with ON DELETE SET NULL; bookings.hotel_id, bookings.company_id and payments.booking_id are RESTRICT (migration 0022). anonymise_traveler() removes the guest name, phone, note and account link from a traveler's bookings and payments before the account goes (PRIV-002). Deleting a hotel with bookings is a 409 instead of erasing them.
- **Verification:** tests/test_financial_records.py (a paid booking with a note: the traveler anonymised and deleted, the booking and payment stay without personal data and still show to the admin and the company; a hotel with bookings 409, without bookings deleted). Integration run: the five foreign keys report SET NULL / RESTRICT on the scratch database.
- **Remaining risk:** None found.

### PRIV-002 — No account deletion or data export

- **Pull request(s):** #77
- **What changed:** GET /me/export: one JSON file (profile, trips with days, items, chats and proposed changes, scans as signed links, bookings, payments, reviews, searches, signed-in devices, consents), no secrets. DELETE /me with the password (owner decision: immediate): 409 while a paid stay is ahead, 403 for company and admin accounts (closed by Egyptora on request); open bookings are cancelled and the company told; bookings and payments stay anonymised (DB-004); trips, chats, share links, scans and their files, reviews (trust recomputed), searches, queued emails, sessions and the account are deleted; an audit row records it. Account & privacy page with "Download my data" and "Delete my account".
- **Verification:** tests/test_account_privacy.py (export contents without secrets or another user's data; a full deletion checked table by table and on disk; 409 with a paid stay ahead; 403 for company and admin). Browser: the download and the deletion. Integration run: export is an attachment with every section; wrong password 400, right one 204; afterwards /me 401, no user, trip, scan or consent rows, the scan file deleted; an admin gets 403; on the demo server a traveler with a paid stay ahead gets 409 naming the booking.
- **Remaining risk:** Company and admin accounts are closed by hand on request (documented in the privacy policy).

### PRIV-001 — No privacy policy, terms of service, cookie/consent or refund policy pages

- **Pull request(s):** #79
- **What changed:** Privacy policy, terms of service and booking/refund policy pages (/privacy, /terms, /refunds), marked as drafts pending a lawyer's review, contact egyptora1@gmail.com (owner input), linked from the footer, sign-up, company sign-up, the booking dialog and Account & privacy. The privacy policy covers what is kept and why, who sees it (the company booked, the AI providers, Paymob, AWS, email, Sentry), cookies (none for tracking), the retention periods, rights under Egypt's Law 151 of 2020, age and changes. Consent is stored per user in `consents` (migration 0023): sign-up (traveler and company) requires accept_terms (version stored); each booking request requires the booking policy (version and booking id). GET /me needs_terms + POST /me/consents ask again when the version changes, with a banner in the app.
- **Verification:** tests/test_consent.py (sign-up without/false/true, a new version asked again, company sign-up, booking consent with the booking id, consents in the export). Browser: privacy page, required sign-up box, the banner for a seeded user gone after "I accept". Integration run: sign-up without the box 422; consents stored with the version; an admin made by create_admin is asked and accepts; 4 booking consents with booking ids on the demo server.
- **Remaining risk:** The texts are drafts: a lawyer must review them before launch (release checklist), and both versions must be bumped together when they change (README).

### PRIV-003 — User content is sent to a third-party AI provider on free-tier models

- **Pull request(s):** #80
- **What changed:** Owner decision: disclosure plus an opt-out. The privacy policy (#79) names the AI providers (OpenRouter and the model companies it routes to; NVIDIA planned), what is sent and that names and emails are not; a note next to every AI feature says what is sent. users.ai_enabled (migration 0024) and an AI switch in Account & privacy: with it off, the model client refuses every call in that user's requests, so nothing is sent and each feature answers with its rules.
- **Verification:** tests/test_ai_switch.py (a question reaches the fake model with the AI on, nothing is sent with it off while the rules answer, another account's request still uses the model). Browser: the switch and the notes. Integration run: the switch flips; with it off the demo hotel search answers 200 from the rules.
- **Why still open:** the acceptance criterion also asks that the provider's terms be reviewed (a no-logging, no-training route or Amazon Bedrock in-region, with a data-processing agreement). That waits for the production model choice (the NVIDIA key is pending): owner and legal task before launch.

### SEC-011 — Uploaded file type is trusted from the client header

- **Pull request(s):** #81
- **What changed:** storage: the file's first bytes must match its declared type (JPEG, PNG, WebP, PDF), otherwise 400; images are decoded and saved again with Pillow (no EXIF, polyglots or trailing data), over 40 MP or unreadable is a 400. Pillow 13 (#85, after pip-audit flagged 12.3).
- **Verification:** tests/test_upload_checks.py (a script as a JPEG, a PNG as a JPEG and a broken JPEG are 400; huge images refused). Integration run: a PNG sent as a JPEG gives 400.
- **Remaining risk:** PDFs (company licences) are checked by their first bytes only; they are private and opened only through signed links (SEC-006).

### PRIV-005 — Scan photos kept with EXIF metadata and reused for training without consent

- **Pull request(s):** #81
- **What changed:** Every uploaded image is decoded and saved again (SEC-011): EXIF and GPS, camera details and anything appended are dropped, orientation kept. The recognizer gets the cleaned photo, so no location reaches the AI provider either. Owner decision: training only with opt-in. scans.training_ok (migration 0025, off for existing scans); the scan page has an opt-in box, off by default; the admin can copy a scan into training images only when it is set (409 otherwise). scripts/clean_uploads.py cleans photos stored before.
- **Verification:** tests/test_upload_checks.py (a photo with GPS and camera EXIF and a hidden payload is stored without them; training 409 without consent, automatic with it; the clean-up script). Integration run: the stored scan has no EXIF, no camera text and no trailing bytes; 0 of 3 live scans allowed for training.
- **Remaining risk:** Run scripts.clean_uploads once on the server after deploying.

### PRIV-004 — No data retention rules

- **Pull request(s):** #82 (and #70)
- **What changed:** Owner decision, stated in the privacy policy: chats 1 year, scan photos 1 year unless allowed for training, searches 90 days, bookings and payments 5 years after the stay, the audit trail 2 years, unconfirmed traveler accounts 30 days, expired sessions 30 days. app/core/retention.py applies them from the daily clean-up job (REL-005); each period is a RETENTION_* setting. The audit trigger allows deleting rows older than 2 years (migration 0026).
- **Verification:** tests/test_retention.py (each kind past and within its period, scan files deleted, training scans kept, unconfirmed accounts older and newer than 30 days, a young audit row still protected). Integration run: the daily job ran on the live database and logged its retention line.
- **Remaining risk:** None found.

### SEC-016 — Shared-trip links never expire and expose private notes

- **Pull request(s):** #83
- **What changed:** Owner decision: notes hidden by default, optional expiry. trips.share_include_notes and share_expires_at (migration 0027); POST /trips/{id}/share takes {include_notes, expires_in_days}; the shared view and copies leave the stops' notes out unless included; an expired link is 404. The share card has the two settings and says what is shared and until when.
- **Verification:** tests/test_sharing.py (a note with a door code absent from the link and from a copy until included; the same token on re-share; an expired link 404 for view and copy). Integration run: a new link reports notes not included and an expiry 7 days ahead.
- **Remaining risk:** None found.

### PRIV-006 — Licences of bundled photos and AI-generated imagery not documented

- **Pull request(s):** #84
- **What changed:** frontend/src/assets/photos/CREDITS.md lists every bundled photo (size, where it is used, source, licence), the logo and the icons. The owner wasn't sure of the sources, so each is marked "to confirm" before launch; the four hotel photos must not pass for a real hotel. tests/test_image_credits.py fails when a photo isn't listed.
- **Verification:** tests/test_image_credits.py. Integration run: 20 entries.
- **Remaining risk:** Confirming each source and licence (or replacing the image) is an owner task before launch (release checklist).
