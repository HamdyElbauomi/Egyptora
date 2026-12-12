# 08 — Business Logic Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-12 after Phase 2 at main 262f7fa · these documents change no application code.

Scope: trips and totals, bookings, payments, reviews and trust score, offers and price alerts, landing content.

What works well (evidence):
- Booking state machine (pending → confirmed → paid, plus rejected/cancelled) with guards in `app/modules/bookings/service.py`.
- Late payment for a closed booking is refunded automatically (`app/modules/payments/service.py:71-75`).
- Free-cancellation deadline computed from the snapshotted policy; tested.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 3 | 2 | 0 | 6 | 2 | 0 | 2 |

**Category score: 56 / 100.** Booking state machine with price/policy snapshots, free-cancellation rules, refunds on late payment, company dashboard numbers tested. Loses points for unlimited review manipulation (BL-001), bookings that never expire / payable after check-in (BL-002), no admin/company cancellation (BL-003), misleading per-person cost (BL-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| BL-001 | Anyone can post unlimited reviews and move a company's trust score | High | Yes | Confirmed | Small | Open |
| BL-002 | Bookings never expire; payment allowed after the stay date | Medium | Yes | Confirmed | Medium | Open |
| BL-003 | No company-side cancellation, no admin intervention on bookings | Medium | No | Confirmed | Medium | Open |
| BL-004 | Trip cost shown 'per person' counts a whole room per night | Medium | No | Confirmed | Small | Open |
| BL-005 | Server 'today' is UTC while the business runs on Egypt time | Low | No | Potential risk | Small | Open |
| BL-006 | Trip totals follow live offer prices, and deleting an offer silently changes trips | Low | No | Confirmed | Medium | Open |

## Findings

### BL-001 — Anyone can post unlimited reviews and move a company's trust score

| Field | Value |
|---|---|
| Issue ID | BL-001 |
| Category | Business Logic |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#40) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 2 |

- **Location:** app/modules/companies/router_public.py:50-80 (`add_review`); app/modules/companies/service.py:118-131 (`trips_with_company`)
- **Current behavior:** A traveler may review a company after merely choosing its offer in one of their trips — no booking or stay needed. One review per trip, but trips are free to create, so one account can post many reviews.
- **Expected behavior:** Only travelers with a paid booking whose stay has ended can review, once per booking.
- **Evidence:** Eligibility query joins Trip → TripDay → Offer by user and company; bookings are not involved.
- **Reproduction steps:** Create a trip, choose the company's offer, POST a 1-star review; repeat with a new trip.
- **Root cause:** Reviews predate bookings.
- **Impact:** Trust score (which ranks 'best value') can be inflated by a company or sabotaged by competitors.
- **Recommended fix:** Base eligibility on bookings with status paid and check_out < today; one review per booking.
- **Acceptance criteria:** Review without a finished paid booking → 403; second review for the same booking → 409.
- **Verification method:** API tests for each case.

#### Resolution (Phase 2, verified 2026-12-12 on main 262f7fa)

- **Pull request(s):** #40
- **What changed:** A review needs a paid booking with the company whose stay has ended, one review per booking (unique constraint). The trust score only moves on such reviews.
- **Verification:** tests/test_reviews_stats.py (only finished, paid stays; one review per booking); integration run on the demo server: reviewing a stay booked a moment ago 403, the seeded finished stay 201 (sentiment negative from the text), the same stay again 409.
- **Remaining risk:** None found.


### BL-002 — Bookings never expire; payment allowed after the stay date

| Field | Value |
|---|---|
| Issue ID | BL-002 |
| Category | Business Logic |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | REL-005 |
| Remediation phase | 3 |

- **Location:** app/modules/bookings/service.py:106-141; app/modules/payments/service.py:34-38
- **Current behavior:** Pending requests stay pending forever; confirmed-but-unpaid bookings hold the company's room forever; `start_payment` only checks status, so a confirmed booking can be paid after check-in has passed.
- **Expected behavior:** Pending requests auto-expire after N hours; confirmed bookings must be paid within a window; no payment once check-in has passed.
- **Evidence:** No date check in start_payment(); no scheduler in the codebase.
- **Reproduction steps:** Create a booking, confirm it, set check_in in the past in the DB, POST /pay → 201.
- **Root cause:** No background jobs (REL-005).
- **Impact:** Stale holds, paying for past dates, disputes.
- **Recommended fix:** Add expiry fields and a scheduled job; reject /pay when check_in <= today.
- **Acceptance criteria:** Expired bookings change status automatically; /pay after check-in → 409.
- **Verification method:** Unit tests with frozen time.

### BL-003 — No company-side cancellation, no admin intervention on bookings

| Field | Value |
|---|---|
| Issue ID | BL-003 |
| Category | Business Logic |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | SEC-014 |
| Remediation phase | 3 |

- **Location:** app/modules/bookings/router_portal.py (reject only while unpaid); app/modules/bookings/router_admin.py (read-only list)
- **Current behavior:** After payment, neither the company nor the admin can cancel or refund (hotel overbooked, force majeure, no-show).
- **Expected behavior:** Defined policy and endpoints for company cancellation with full refund, and admin refund/cancel with audit.
- **Evidence:** Only GET in router_admin.py; reject() refuses paid bookings.
- **Reproduction steps:** Try to reject a paid booking as the company → 409.
- **Root cause:** Scope of first version.
- **Impact:** Support has no tool to resolve disputes.
- **Recommended fix:** Add admin refund/cancel and company cancel-with-refund, with audit (SEC-014).
- **Acceptance criteria:** Admin can refund a paid booking; traveler notified.
- **Verification method:** API tests.

### BL-004 — Trip cost shown 'per person' counts a whole room per night

| Field | Value |
|---|---|
| Issue ID | BL-004 |
| Category | Business Logic |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 3 |

- **Location:** app/modules/trips/totals.py:21-31; frontend trip cost card ('Estimated cost per person')
- **Current behavior:** total_cost = items + full price_per_night of each chosen offer, regardless of `travelers` or rooms. Two travelers sharing a room see double the real per-person hotel cost.
- **Expected behavior:** Hotel cost divided by occupancy (or rooms × price shown as a total for the group) consistently with the label.
- **Evidence:** recalculate_total sums Offer.price_per_night only.
- **Reproduction steps:** Set travelers=2 on a trip; cost per person is unchanged.
- **Root cause:** travelers was added later (#23) without changing totals.
- **Impact:** Misleading prices; budget warnings wrong.
- **Recommended fix:** Decide the model (per room vs per person) and apply it in totals, summary and UI labels.
- **Acceptance criteria:** Totals change with travelers/rooms as documented.
- **Verification method:** Unit tests for totals.

### BL-005 — Server 'today' is UTC while the business runs on Egypt time

| Field | Value |
|---|---|
| Issue ID | BL-005 |
| Category | Business Logic |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Potential risk |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 3 |

- **Location:** app/modules/bookings/service.py:38, :69, :124, :186 (`date.today()`)
- **Current behavior:** Date rules use the server's local date (UTC in containers). Between 00:00 and 02:00 Egypt time the server still thinks it is yesterday.
- **Expected behavior:** Business dates computed in Africa/Cairo.
- **Evidence:** Calls to date.today() in date rules.
- **Reproduction steps:** Run with TZ=UTC at 23:30 UTC and book for 'today' in Cairo.
- **Root cause:** Implicit timezone.
- **Impact:** Edge-case refusals or extra free-cancellation hours.
- **Recommended fix:** Use a single `today_in_cairo()` helper.
- **Acceptance criteria:** Rules use Cairo date regardless of server TZ.
- **Verification method:** Unit tests with frozen time.

### BL-006 — Trip totals follow live offer prices, and deleting an offer silently changes trips

| Field | Value |
|---|---|
| Issue ID | BL-006 |
| Category | Business Logic |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | None |
| Remediation phase | 3 |

- **Location:** app/modules/trips/totals.py:21-31; app/modules/offers/router_portal.py:179-184 (`delete_offer`)
- **Current behavior:** A trip's hotel cost always reads the current price; when a company changes or deletes an offer, saved trips change without notice.
- **Expected behavior:** Snapshot the price when chosen and notify the traveler when an offer they use changes or disappears.
- **Evidence:** Totals join live Offer rows.
- **Reproduction steps:** Choose an offer, raise its price as the company, reload the trip.
- **Root cause:** No snapshot on trip_days.
- **Impact:** Surprise price changes.
- **Recommended fix:** Store chosen price on trip_days; show 'price changed' badges.
- **Acceptance criteria:** Trip shows the price at choice time and a change notice.
- **Verification method:** Unit tests.
