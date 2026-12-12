# 23 — Phase 3 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-12 after Phase 3 at main 602bfde · these documents change no application code.

## Verdict

**Phase 3 is complete.** Its ten issues (BE-009, BE-008, BE-003, BE-004, BL-002, BL-003, BE-010, BL-004, BL-005, BL-006) are resolved and verified, on their own and together with the Phase 1 and Phase 2 fixes. Every backend and frontend check passes on main (602bfde). Every Business Logic issue in the audit is now resolved.

One problem appeared inside the phase and was fixed before it ended: migration 0011 (from #50) failed on an empty database, because PostgreSQL refuses a new enum value in the transaction that added it; CI caught it in #51, which fixed it. No regression in Phases 1–2. The overall recommendation is still **NOT READY**: 21 open release blockers in Phases 4–8.

Phase 4 has not started.

## Owner decisions applied

| Date | Decision | Issue |
|---|---|---|
| 2026-12-12 | No real payments at launch; live payments stay switchable. Verify against Paymob's docs, not a sandbox | BE-009 |
| 2026-12-12 | The company has 24 hours to answer, the traveler 24 hours to pay | BL-002 |
| 2026-12-12 | Both the company and the admin can cancel a paid booking, with a full refund | BL-003 |
| 2026-12-12 | Show the group total and each person's share; rooms of two | BL-004 |

## Timeline

Dates are merge dates in UTC.

| Date | Step | PR |
|---|---|---|
| 2026-12-12 | BL-005 business dates in Cairo time | #46 |
| 2026-12-12 | BE-008 callback amount and currency; BE-009 adapter checked against Paymob's docs | #47 |
| 2026-12-12 | BE-003 row locks on booking and payment changes | #48 |
| 2026-12-12 | BE-004 repeated booking requests and Pay presses return the first result | #49 |
| 2026-12-12 | BL-002 bookings expire (24 h to answer, 24 h to pay, nothing after check-in) | #50 |
| 2026-12-12 | BL-003 company and admin cancellation with full refunds; fix for migration 0011 on an empty database | #51 |
| 2026-12-12 | BE-010 failed refunds listed for the admin | #52 |
| 2026-12-12 | BL-004 per-person share and group total, rooms of two | #53 |
| 2026-12-12 | BL-006 trips keep the hotel price they were planned with | #54 |
| 2026-12-12 | Re-audit, integration run repeated, documents updated | #28 (docs) |

## Checks on main 602bfde

| Check | Result |
|---|---|
| Backend tests | 399 passed (332 after Phase 2); coverage 96% (95%) |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | No new upgrade operations; head is 0015; an empty database upgrades to head; each new migration downgrades and upgrades |
| pip-audit (requirements.txt, requirements-dev.txt) | No known vulnerabilities |
| Frontend lint, typecheck, unit tests, build | Pass; 21 tests; JS chunk 666.86 kB (659.67 kB after Phase 2) |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #46–#54 | `test` and `frontend` passed on every merged commit |

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| BL-005 | #46 | Rules use Cairo date regardless of server TZ. | Met | tests/test_clock.py: 23:59 vs 00:30 Cairo in winter and summer; at 00:30 Cairo on the 13th (still the 12th in UTC) a check-in on the 12th is refused as past and one on the 13th accepted. |
| BE-009 | #47 | Sandbox payment, decline and refund work; recorded callback verifies. | Met within the owner decision: checked against Paymob's documentation; the sandbox run is required before real payments | tests/test_paymob_contract.py (HMAC sample string, Egypt sample, booleans, Intention body, declined callback) and tests/test_bookings.py (refund request and auth header). |
| BE-008 | #47 | Mismatched callbacks leave the payment pending and are logged. | Met | tests/test_paymob_contract.py: 10 EGP, 1 piastre more, USD and "abc" all leave the payment pending and the booking confirmed, the warning is logged without personal data, and the right callback afterwards still pays. |
| BE-003 | #48 | Concurrent transition tests always end in a valid state. | Met | tests/test_booking_races.py: two real database sessions, one holding the lock: a payment arriving during a cancel waits and is refunded; a reject during payment waits and gets 409; a repeated callback is ignored; with the locks removed these three tests fail. Plus 9 confirm/reject/cancel requests at once over the API (never a 500, final status consistent). Integration run with 2 workers: Pay pressed 5 times at once → one payment row. |
| BE-004 | #49 | Repeated requests with the same key return the same resource. | Met, with natural keys instead of an Idempotency-Key header (repeated requests return the same resource) | tests/test_idempotency.py (twice, 5 copies at once, other dates/rooms/after cancel, Pay twice, Pay ×3 with Paymob = one Intention call, declined or old attempt). Integration run with 2 workers: 201 then 200 with the same id; 5 copies at once → one 201, four 200s, one booking. |
| BL-002 | #50, #51 | Expired bookings change status automatically; /pay after check-in → 409. | Met | tests/test_booking_expiry.py (10 tests: 23 h vs 24 h, late confirm and pay 409 even without a sweep, same-day booking due at midnight Cairo, paying on the check-in day works, check-in passed, money after expiry refunded, paid never expires, the scheduler command, filters). Integration run: a new request's deadline is created_at + 1 day; 25 hours later it is expired ("The company didn't answer within 24 hours", by system) and confirming gives 409; the scheduler command finds nothing left. |
| BL-003 | #51 | Admin can refund a paid booking; traveler notified. | Met | tests/test_staff_cancel.py (refund past the free-cancellation date, rules, other company 404, admin paid and pending, roles 403, refused refund 502, who ended it). Integration run: Sunrise cancels a paid booking → cancelled by company, payment refunded; the admin cancels a booking → by admin; every ended booking records who. |
| BE-010 | #52 | Failed refunds appear in the admin overview. | Met | tests/test_refunds_due.py (listed and logged without personal data, retry until it works then 409, roles, a working refund lists nothing). Integration run: list empty and overview count 0 after the normal flows. |
| BL-004 | #53 | Totals change with travelers/rooms as documented. | Met | tests/test_trip_costs.py (rooms for 0–5 travelers, costs for 1–4, 1 → 2 → 3 travelers on a real trip, budget per person, summary agrees) and frontend tripMath tests. Integration run: the sample trip with 1, 2, 3 travelers gives 1 room 4800 each; 1 room 2400 each (4800 group); 2 rooms 3200 each (9600 group). |
| BL-006 | #54 | Trip shows the price at choice time and a change notice. | Met | tests/test_trip_prices.py (price change kept and shown, choose again, deleted offer named and total recalculated, paused flagged, listener). Integration run: the company raises a chosen offer by 500 → the trip total stays the same and the night shows 1200, now 1700, changed. |

## Working together

The integration run from Phases 1–2, repeated with the Phase 3 checks added: a scratch role and two scratch databases migrated from empty, settings passed explicitly, everything dropped afterwards. "Live" = ENVIRONMENT=prod with Paymob placeholders; "Demo" = ENVIRONMENT=prod, DEMO_MODE=true, fake payments. **Both servers ran 2 workers.** Every Phase 1 and Phase 2 check gave the same result as in the Phase 2 run.

| Check (demo server unless noted) | Result |
|---|---|
| `alembic upgrade head` on both empty databases | exit 0 (0001 → 0015 in one run) |
| Same booking request twice | 201 then 200, same booking |
| 5 copies of a booking request at once | one 201, four 200s; one booking in the database |
| Pay pressed 5 times at once | one payment id; one payment row |
| A new request's deadline | created_at + 1 day |
| The same request 25 hours later | `expired`, "The company didn't answer within 24 hours", by system; confirming it now → 409 |
| `python -m scripts.expire_bookings` | "expired 0 booking(s)" (the requests had already expired it) |
| Sunrise cancels its paid booking | cancelled, by company, payment refunded |
| The admin cancels a confirmed booking | cancelled, by admin |
| Who ended each booking | cancelled by admin 1, cancelled by company 1, expired by system 1 |
| Refunds due / overview count | [] / 0 |
| Sample trip with 1, 2, 3 travelers | 1 room 4,800 each; 1 room 2,400 each (4,800 group); 2 rooms 3,200 each (9,600 group) |
| Company raises a chosen offer by 500 | trip total unchanged (3,200); the night shows 1,200, now 1,700, changed |
| Responses with status 500 in the live and demo logs | 0 and 0 |
| Browser (local stack) | "Answer by" / "Pay by" in Egypt time; company and admin cancel dialogs; refunds panel; per-person and group cost; price-change notice |

## Regressions and gaps found during Phase 3

1. **Migration 0011 on an empty database (fixed in #51).** A fresh database runs every migration in one transaction, and PostgreSQL refuses to use the new enum value `expired` (needed by 0012's backfill) in that transaction. The value is now added in its own commit. Databases already past 0011 were unaffected. Lesson kept in the integration run: it always migrates from empty.
2. **Found and fixed inside BE-009:** the refund sent `transaction_id` as text while Paymob documents an integer, and `"false"` sent as text counted as true.
3. **Points checked where the fixes meet:**
   - expiry and locks: confirm and pay check the deadline after locking, so a late answer can't slip through between sweeps;
   - expiry and payments: money after expiry is refunded by `settle()`, and listed for the admin if that refund fails (BE-010);
   - idempotency and locks: the Pay button relies on the booking lock, the booking request on a lock on the traveler's row;
   - per-person costs and price snapshots: totals use the snapshot price and the rooms rule together, and the summary shows the trip's own figure.

No other regression: the tests from Phase 2 still pass. Existing tests changed on purpose: the Paymob refund id is now an integer; tests that used `date.today()` use the Cairo date (8 places in 3 files); the smoke test's endpoint count went from 125 to 129 (two cancel routes, two refund routes).

## Remaining risks before launch (outside Phase 3)

- Schedule `python -m scripts.expire_bookings` every ~15 minutes on the server so expiry emails go out on time (no background worker yet, REL-005).
- Before switching real payments on: run a Paymob sandbox payment, decline and refund (BE-009) and set the callback URL in Paymob's dashboard.
- A general audit trail for admin and company actions is SEC-014 (Phase 5); bookings already record who ended them.
- Blocking calls in async routes (BE-002) and model-call timeouts (PERF-002) are Phase 4.

## Issue details

### BL-005 — Server 'today' is UTC while the business runs on Egypt time

- **Pull request(s):** #46
- **What changed:** New app/core/clock.py: clock.today() is the Africa/Cairo date (summer time included). Every date.today() in the app uses it (booking and payment rules, offer validity, reviews, trip dates, seeds), and the admin trend groups by Cairo day. tzdata added for images without system zone data.
- **Verification:** tests/test_clock.py: 23:59 vs 00:30 Cairo in winter and summer; at 00:30 Cairo on the 13th (still the 12th in UTC) a check-in on the 12th is refused as past and one on the 13th accepted.
- **Remaining risk:** None found.

### BE-009 — Paymob integration not verified against Paymob (only a mocked API)

- **Pull request(s):** #47
- **What changed:** Owner decision (2026-12-12): the launch takes no real payments; live payments stay switchable. So the adapter was checked against Paymob's published documentation instead of a sandbox run: the HMAC message matches Paymob's own sample string exactly, and the Intention body (amount in cents, integer integration ids, items adding up, special_reference returned as merchant_order_id, callback URLs, Token secret key) and the refund request follow the docs. Two differences were found and fixed: the refund sends transaction_id as an integer, and "true"/"false" sent as text are read correctly (a text "false" counted as true before). The provider docstring and the README say what was and wasn't checked.
- **Verification:** tests/test_paymob_contract.py (HMAC sample string, Egypt sample, booleans, Intention body, declined callback) and tests/test_bookings.py (refund request and auth header).
- **Remaining risk:** Acceptance deviation by owner decision: no sandbox payment, decline or refund was run. Run them with Paymob test keys before switching real payments on (README, release checklist).

### BE-008 — Paymob callback does not verify amount and currency

- **Pull request(s):** #47
- **What changed:** The webhook compares amount_cents with the payment's amount × 100 and the currency with the payment's before settling. A correctly signed callback with another amount or currency (or a non-numeric amount) changes nothing and logs a warning with the payment id and the two amounts, no personal data; Paymob still gets 200.
- **Verification:** tests/test_paymob_contract.py: 10 EGP, 1 piastre more, USD and "abc" all leave the payment pending and the booking confirmed, the warning is logged without personal data, and the right callback afterwards still pays.
- **Remaining risk:** None found.

### BE-003 — Booking status changes are not protected against concurrent updates

- **Pull request(s):** #48
- **What changed:** Status changes lock the booking row (SELECT … FOR UPDATE, read again under the lock): confirm, reject, traveler cancel, company/admin cancel, starting a payment, and settle(), which locks the booking, then the payment, and re-reads both. Every path takes the locks in the same order (booking, then payment).
- **Verification:** tests/test_booking_races.py: two real database sessions, one holding the lock: a payment arriving during a cancel waits and is refunded; a reject during payment waits and gets 409; a repeated callback is ignored; with the locks removed these three tests fail. Plus 9 confirm/reject/cancel requests at once over the API (never a 500, final status consistent). Integration run with 2 workers: Pay pressed 5 times at once → one payment row.
- **Remaining risk:** None found.

### BE-004 — No idempotency for booking creation and payment start

- **Pull request(s):** #49
- **What changed:** Natural keys instead of an Idempotency-Key header: the same booking request (offer, check-in, nights, rooms) while the traveler's request is open returns that booking with 200, under a lock on the traveler's row so copies sent together make one booking; Pay within 30 minutes of a pending attempt returns it with 200 and the same checkout link (one call to Paymob). Declined or older attempts are not reused.
- **Verification:** tests/test_idempotency.py (twice, 5 copies at once, other dates/rooms/after cancel, Pay twice, Pay ×3 with Paymob = one Intention call, declined or old attempt). Integration run with 2 workers: 201 then 200 with the same id; 5 copies at once → one 201, four 200s, one booking.
- **Remaining risk:** A traveler who really wants two identical rooms requests rooms=2 instead (by design).

### BL-002 — Bookings never expire; payment allowed after the stay date

- **Pull request(s):** #50, #51
- **What changed:** Owner decision: 24 hours for the company to answer and 24 hours to pay; no payment after the check-in day (Cairo time). New status "expired" (migration 0011) with the reason in cancel_reason. Booking routes expire overdue bookings first (one UPDATE); confirm and pay check their own booking's deadline after locking it; money arriving after expiry is refunded; `python -m scripts.expire_bookings` does the sweep for a scheduler so the emails go out on time. BookingOut.expires_at; the traveler sees "Pay by" and the company "Answer by", in Egypt time. #51 fixed migration 0011 for fresh databases (the enum value is added in its own commit).
- **Verification:** tests/test_booking_expiry.py (10 tests: 23 h vs 24 h, late confirm and pay 409 even without a sweep, same-day booking due at midnight Cairo, paying on the check-in day works, check-in passed, money after expiry refunded, paid never expires, the scheduler command, filters). Integration run: a new request's deadline is created_at + 1 day; 25 hours later it is expired ("The company didn't answer within 24 hours", by system) and confirming gives 409; the scheduler command finds nothing left.
- **Remaining risk:** The emails depend on traffic or on the scheduler: schedule `scripts.expire_bookings` (every ~15 minutes) on the server. No background worker yet (REL-005).

### BL-003 — No company-side cancellation, no admin intervention on bookings

- **Pull request(s):** #51
- **What changed:** Owner decision: both the company and the admin can cancel, with a full refund. POST /company/bookings/{id}/cancel (paid bookings until the stay ends; unpaid ones use reject) and POST /admin/bookings/{id}/cancel (any pending, confirmed or paid booking), each with a reason; a paid booking is refunded in full whatever the policy; a refused refund is a 502 that changes nothing. The traveler gets an email with the reason (the company too when the admin cancels). bookings.cancelled_by and cancelled_by_user_id (migration 0012) record who ended every booking. Frontend: "Cancel & refund" for companies and the admin with a reason dialog.
- **Verification:** tests/test_staff_cancel.py (refund past the free-cancellation date, rules, other company 404, admin paid and pending, roles 403, refused refund 502, who ended it). Integration run: Sunrise cancels a paid booking → cancelled by company, payment refunded; the admin cancels a booking → by admin; every ended booking records who.
- **Remaining risk:** A general audit trail for admin and company actions remains SEC-014 (Phase 5); this records who ended each booking.

### BE-010 — Refund failure leaves a paid booking for a closed request without alert

- **Pull request(s):** #52
- **What changed:** When money arrives for a closed booking and the automatic refund fails, the payment is marked refund_due (migration 0013) and an ERROR is logged with ids only. The admin overview counts them, the admin bookings page lists them with a Retry refund button (POST /admin/payments/{id}/refund; 502 and still listed if the provider refuses again).
- **Verification:** tests/test_refunds_due.py (listed and logged without personal data, retry until it works then 409, roles, a working refund lists nothing). Integration run: list empty and overview count 0 after the normal flows.
- **Remaining risk:** Alerting outside the app (email, pager) comes with OBS-002.

### BL-004 — Trip cost shown 'per person' counts a whole room per night

- **Pull request(s):** #53
- **What changed:** Owner decision: show the group total and each person's share, with rooms of two (rooms = travelers / 2 rounded up). trips.group_cost (migration 0014, existing trips recalculated) = items × travelers + room price × rooms per night; total_cost stays the per-person figure budgets are compared with, now the group cost shared equally. Changing travelers changes the cost. The summary uses the same per-person figures (its total is the trip's own), hotel subtotals include the rooms, and the booking form from a trip suggests the trip's rooms. The trip and summary show "EGP X for N travelers · R rooms of two".
- **Verification:** tests/test_trip_costs.py (rooms for 0–5 travelers, costs for 1–4, 1 → 2 → 3 travelers on a real trip, budget per person, summary agrees) and frontend tripMath tests. Integration run: the sample trip with 1, 2, 3 travelers gives 1 room 4800 each; 1 room 2400 each (4800 group); 2 rooms 3200 each (9600 group).
- **Remaining risk:** Rooms of two is an assumption shown to the traveler; a single-room or family-room choice would be a later feature.

### BL-006 — Trip totals follow live offer prices, and deleting an offer silently changes trips

- **Pull request(s):** #54
- **What changed:** trip_days.offer_price (migration 0015) is the price per night when the offer was chosen; totals use it, so price changes no longer move saved trips. The trip shows the offer's current price, price_changed and available (paused/expired); choosing the offer again takes the new price; a model listener drops the snapshot whenever code picks a different offer (chat, regenerate). Deleting an offer records which one it was on the night (removed_offer) and recalculates the affected trips; the trip page says so.
- **Verification:** tests/test_trip_prices.py (price change kept and shown, choose again, deleted offer named and total recalculated, paused flagged, listener). Integration run: the company raises a chosen offer by 500 → the trip total stays the same and the night shows 1200, now 1700, changed.
- **Remaining risk:** Travelers are told in the trip, not by email.
