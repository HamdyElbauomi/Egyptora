# 08 — Business Logic Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-13 after Phase 5 at main 617befa · these documents change no application code.

Scope: trips and totals, bookings, payments, reviews and trust score, offers and price alerts, landing content.

What works well (evidence):
- Booking state machine (pending → confirmed → paid, plus rejected/cancelled) with guards in `app/modules/bookings/service.py`.
- Late payment for a closed booking is refunded automatically (`app/modules/payments/service.py:71-75`).
- Free-cancellation deadline computed from the snapshotted policy; tested.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 3 | 2 | 0 | 6 | 2 | 6 | 0 |

**Category score: 56 / 100.** Booking state machine with price/policy snapshots, free-cancellation rules, refunds on late payment, company dashboard numbers tested. Loses points for unlimited review manipulation (BL-001), bookings that never expire / payable after check-in (BL-002), no admin/company cancellation (BL-003), misleading per-person cost (BL-004).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| BL-001 | Anyone can post unlimited reviews and move a company's trust score | High | Yes | Confirmed | Small | Resolved (#40) |
| BL-002 | Bookings never expire; payment allowed after the stay date | Medium | Yes | Confirmed | Medium | Resolved (#50, #51) |
| BL-003 | No company-side cancellation, no admin intervention on bookings | Medium | No | Confirmed | Medium | Resolved (#51) |
| BL-004 | Trip cost shown 'per person' counts a whole room per night | Medium | No | Confirmed | Small | Resolved (#53) |
| BL-005 | Server 'today' is UTC while the business runs on Egypt time | Low | No | Potential risk | Small | Resolved (#46) |
| BL-006 | Trip totals follow live offer prices, and deleting an offer silently changes trips | Low | No | Confirmed | Medium | Resolved (#54) |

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
| Status | Resolved (#50, #51) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #50, #51
- **What changed:** Owner decision: 24 hours for the company to answer and 24 hours to pay; no payment after the check-in day (Cairo time). New status "expired" (migration 0011) with the reason in cancel_reason. Booking routes expire overdue bookings first (one UPDATE); confirm and pay check their own booking's deadline after locking it; money arriving after expiry is refunded; `python -m scripts.expire_bookings` does the sweep for a scheduler so the emails go out on time. BookingOut.expires_at; the traveler sees "Pay by" and the company "Answer by", in Egypt time. #51 fixed migration 0011 for fresh databases (the enum value is added in its own commit).
- **Verification:** tests/test_booking_expiry.py (10 tests: 23 h vs 24 h, late confirm and pay 409 even without a sweep, same-day booking due at midnight Cairo, paying on the check-in day works, check-in passed, money after expiry refunded, paid never expires, the scheduler command, filters). Integration run: a new request's deadline is created_at + 1 day; 25 hours later it is expired ("The company didn't answer within 24 hours", by system) and confirming gives 409; the scheduler command finds nothing left.
- **Remaining risk:** The emails depend on traffic or on the scheduler: schedule `scripts.expire_bookings` (every ~15 minutes) on the server. No background worker yet (REL-005). *Phase 5: the job worker (#70) runs this sweep every 15 minutes; run `python -m scripts.worker` next to the API.*


### BL-003 — No company-side cancellation, no admin intervention on bookings

| Field | Value |
|---|---|
| Issue ID | BL-003 |
| Category | Business Logic |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#51) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #51
- **What changed:** Owner decision: both the company and the admin can cancel, with a full refund. POST /company/bookings/{id}/cancel (paid bookings until the stay ends; unpaid ones use reject) and POST /admin/bookings/{id}/cancel (any pending, confirmed or paid booking), each with a reason; a paid booking is refunded in full whatever the policy; a refused refund is a 502 that changes nothing. The traveler gets an email with the reason (the company too when the admin cancels). bookings.cancelled_by and cancelled_by_user_id (migration 0012) record who ended every booking. Frontend: "Cancel & refund" for companies and the admin with a reason dialog.
- **Verification:** tests/test_staff_cancel.py (refund past the free-cancellation date, rules, other company 404, admin paid and pending, roles 403, refused refund 502, who ended it). Integration run: Sunrise cancels a paid booking → cancelled by company, payment refunded; the admin cancels a booking → by admin; every ended booking records who.
- **Remaining risk:** A general audit trail for admin and company actions remains SEC-014 (Phase 5); this records who ended each booking.


### BL-004 — Trip cost shown 'per person' counts a whole room per night

| Field | Value |
|---|---|
| Issue ID | BL-004 |
| Category | Business Logic |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#53) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #53
- **What changed:** Owner decision: show the group total and each person's share, with rooms of two (rooms = travelers / 2 rounded up). trips.group_cost (migration 0014, existing trips recalculated) = items × travelers + room price × rooms per night; total_cost stays the per-person figure budgets are compared with, now the group cost shared equally. Changing travelers changes the cost. The summary uses the same per-person figures (its total is the trip's own), hotel subtotals include the rooms, and the booking form from a trip suggests the trip's rooms. The trip and summary show "EGP X for N travelers · R rooms of two".
- **Verification:** tests/test_trip_costs.py (rooms for 0–5 travelers, costs for 1–4, 1 → 2 → 3 travelers on a real trip, budget per person, summary agrees) and frontend tripMath tests. Integration run: the sample trip with 1, 2, 3 travelers gives 1 room 4800 each; 1 room 2400 each (4800 group); 2 rooms 3200 each (9600 group).
- **Remaining risk:** Rooms of two is an assumption shown to the traveler; a single-room or family-room choice would be a later feature.


### BL-005 — Server 'today' is UTC while the business runs on Egypt time

| Field | Value |
|---|---|
| Issue ID | BL-005 |
| Category | Business Logic |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#46) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #46
- **What changed:** New app/core/clock.py: clock.today() is the Africa/Cairo date (summer time included). Every date.today() in the app uses it (booking and payment rules, offer validity, reviews, trip dates, seeds), and the admin trend groups by Cairo day. tzdata added for images without system zone data.
- **Verification:** tests/test_clock.py: 23:59 vs 00:30 Cairo in winter and summer; at 00:30 Cairo on the 13th (still the 12th in UTC) a check-in on the 12th is refused as past and one on the 13th accepted.
- **Remaining risk:** None found.


### BL-006 — Trip totals follow live offer prices, and deleting an offer silently changes trips

| Field | Value |
|---|---|
| Issue ID | BL-006 |
| Category | Business Logic |
| Severity | Low |
| Release blocker | No |
| Status | Resolved (#54) |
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

#### Resolution (Phase 3, verified 2026-12-12 on main 602bfde)

- **Pull request(s):** #54
- **What changed:** trip_days.offer_price (migration 0015) is the price per night when the offer was chosen; totals use it, so price changes no longer move saved trips. The trip shows the offer's current price, price_changed and available (paused/expired); choosing the offer again takes the new price; a model listener drops the snapshot whenever code picks a different offer (chat, regenerate). Deleting an offer records which one it was on the night (removed_offer) and recalculates the affected trips; the trip page says so.
- **Verification:** tests/test_trip_prices.py (price change kept and shown, choose again, deleted offer named and total recalculated, paused flagged, listener). Integration run: the company raises a chosen offer by 500 → the trip total stays the same and the night shows 1200, now 1700, changed.
- **Remaining risk:** Travelers are told in the trip, not by email.
