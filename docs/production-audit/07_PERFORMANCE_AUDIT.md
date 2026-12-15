# 07 — Performance & Scalability Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: request cost (SQL queries per endpoint), single-worker throughput, blocking work, frontend bundle, scale scenarios.

All numbers below were **measured** on the audit container (2 vCPU, 1 uvicorn worker, local PostgreSQL 16, seeded data). They are not production numbers. Anything about 100–10,000 users is an **estimate** and labelled as such.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 3 | 1 | 0 | 5 | 1 | 2 | 0 |

**Category score: 58 / 100.** Measured locally: /hotels 182 req/s, /landing 73 req/s on one worker; most endpoints use 2–12 queries. Loses points for model calls holding worker threads (PERF-002), /admin/stats at 107 queries (PERF-003), no caching, and no load test at target scale (PERF-005).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| PERF-001 | Single worker measured: ~73 req/s on the landing endpoint, ~6 logins/s | Medium | No | Confirmed | Medium | Open (partly addressed in #64; staging load test in Phase 8) |
| PERF-002 | Model calls hold threadpool threads for up to 25 s | High | Yes | Confirmed | Medium | Resolved (#57) |
| PERF-003 | N+1 query patterns on list endpoints | Medium | No | Confirmed | Small | Resolved (#63) |
| PERF-004 | Frontend ships one 653 kB JavaScript bundle | Low | No | Confirmed | Small | Open |
| PERF-005 | No capacity model for 1,000–10,000 concurrent users | Medium | No | Potential risk | Medium | Open |


## Measured results (audit container, not production)

SQL statements per request, counted with a SQLAlchemy `before_cursor_execute` listener on seeded data:

| Endpoint | Queries |
|---|---|
| GET /api/v1/hotels?limit=50 | 2 |
| GET /api/v1/hotels/1/offers | 2 |
| GET /api/v1/trips | 3 |
| GET /api/v1/trips/1 | 8 |
| GET /api/v1/company/bookings (1 booking) | 7 |
| GET /api/v1/admin/bookings | 9 |
| GET /api/v1/landing | 12 |
| GET /api/v1/admin/stats | 107 |

Throughput, one uvicorn worker, 2 vCPU, local PostgreSQL, httpx async load script (fixed request count, fixed concurrency):

| Endpoint | Concurrency | Requests/s | p50 | p95 |
|---|---|---|---|---|
| GET /api/v1/hotels | 20 | 181.7 | 101 ms | 156 ms |
| GET /api/v1/landing | 20 | 72.9 | 264 ms | 367 ms |
| POST /api/v1/auth/login | 10 | 6.2 | 1,617 ms | 1,711 ms |

Login is CPU-bound by bcrypt (default cost 12): about 160 ms of CPU per login on this machine.

Frontend: one JS chunk of 652.58 kB (178.91 kB gzip) plus CSS and fonts (`npm run build`).

## Load scenarios (ESTIMATES — not measured)

Assumption used only for these estimates: an active user makes about one API request every 10 seconds, so N concurrent users ≈ N/10 requests per second, mostly cheap reads. AI calls are not covered by these numbers: they depend on the model provider, and the current free tier allows roughly 50 model requests per day in total.

| Users (concurrent) | ≈ Requests/s | What the current code needs (estimate) | Blocking issues |
|---|---|---|---|
| 10 | ~1 | One instance, one worker is enough for non-AI traffic. AI features limited by the free model quota within a day. | AI-001 |
| 100 | ~10 | One instance with 2–4 workers handles reads; a burst of ~20 simultaneous logins takes ~3 s; AI chat/search need a paid model and quotas. | AI-001, PERF-002, BE-002 |
| 1,000 | ~100 | Several stateless instances behind a load balancer (needs S3 uploads, AWS-001), connection budget or RDS Proxy (DB-006), caching of /landing and catalog, rate limits (SEC-005), AI calls off the request threads. | AWS-001, DB-006, PERF-002, PERF-003, SEC-005 |
| 10,000 | ~1,000 | Autoscaled fleet, CDN caching for public GETs, read replica for heavy reads, queue-based AI with streaming, pgvector, background workers for email and expiry. Requires a real load test to size. | All of the above + AI-007, REL-005, PERF-005 |

## Findings

### PERF-001 — Single worker measured: ~73 req/s on the landing endpoint, ~6 logins/s

| Field | Value |
|---|---|
| Issue ID | PERF-001 |
| Category | Performance & Scalability |
| Severity | Medium |
| Release blocker | No |
| Status | Open (partly addressed in #64; staging load test in Phase 8) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | QA-004 |
| Remediation phase | 4 |

- **Location:** Measured locally (2 vCPU container, 1 uvicorn worker, local PostgreSQL): GET /landing 72.9 req/s p95 367 ms at 20 concurrent; GET /hotels 181.7 req/s p95 156 ms; POST /auth/login 6.2 req/s p95 1.7 s at 10 concurrent
- **Current behavior:** Bcrypt cost and the landing page's 12 queries limit throughput; there is no caching.
- **Expected behavior:** Capacity planned for the target load with caching of public, rarely changing responses.
- **Evidence:** Numbers above (local, not production hardware).
- **Reproduction steps:** Scripts in 19_AUDIT_COVERAGE.md.
- **Root cause:** No caching; CPU-bound hashing.
- **Impact:** At 1,000+ concurrent users, several instances are needed; login spikes saturate CPU.
- **Recommended fix:** Cache GET /landing, /cities, /interests (CloudFront or in-app TTL); run several workers per instance; size bcrypt cost deliberately.
- **Acceptance criteria:** Load test in staging meets the agreed SLO.
- **Verification method:** k6/Locust test (QA-004).

#### Phase 4 progress (2026-12-13, main 93856ce) — still open

- **Pull request(s):** #64 (and #63, PERF-003)
- **What changed:** GET /landing, /cities and /interests are cached per worker for PUBLIC_CACHE_SECONDS (60) and sent with Cache-Control for a CDN; admin and company changes clear the worker's copy at once. New `python -m scripts.load_test` for staging. The README explains sizing (one worker per vCPU; sign-in ≈ 4 per second per core with bcrypt cost 12, kept on purpose) and proposes targets.
- **Measured (local, 1 worker, 20 clients):** /landing 117 → ~1,000 req/s, p95 279 → 62 ms (the load generator is now the limit); /cities 354 → ~1,030; /interests 557 → ~1,036; /hotels 222 (not cached); sign-in 8.4 req/s, p95 1.3 s (unchanged by design).
- **Why still open:** the acceptance criterion is a load test **in staging** against agreed targets; staging is Phase 8. Run scripts.load_test there and close this issue with the numbers.


### PERF-002 — Model calls hold threadpool threads for up to 25 s

| Field | Value |
|---|---|
| Issue ID | PERF-002 |
| Category | Performance & Scalability |
| Severity | High |
| Release blocker | Yes |
| Status | Resolved (#57) |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | BE-002, AI-002 |
| Remediation phase | 4 |

- **Location:** app/ai/llm.py:63-69 (sync httpx, timeout 25 s); sync endpoints for chat, hotel search, Q&A
- **Current behavior:** FastAPI runs sync endpoints in a threadpool (40 threads by default). 40 slow model calls block every other sync endpoint on that worker.
- **Expected behavior:** Model calls isolated (async client with concurrency limits, or a queue) so ordinary endpoints stay responsive.
- **Evidence:** Synchronous httpx.post inside sync handlers.
- **Reproduction steps:** With a slow mocked model, run 50 concurrent chat messages and measure GET /trips latency.
- **Root cause:** Synchronous design.
- **Impact:** AI slowness becomes a full outage under moderate load.
- **Recommended fix:** Use httpx.AsyncClient with a semaphore, or move AI work to a queue with polling/streaming; lower timeouts (AI-002).
- **Acceptance criteria:** Ordinary endpoints keep p95 under SLO while AI calls are slow.
- **Verification method:** Load test with mocked latency.

#### Resolution (Phase 4, verified 2026-12-13 on main 93856ce)

- **Pull request(s):** #57
- **What changed:** At most LLM_MAX_CONCURRENT (8) model calls wait on the network at once per worker; a call that can't get a slot within LLM_QUEUE_SECONDS (1 s) answers from the rules. Chat, place Q&A, hotel search and scans end their read-only transaction before calling the model (release_connection), so no database connection is held while it thinks.
- **Verification:** tests/test_llm_concurrency.py (10 calls, cap 3: 3 reach the model, 7 turned away in < 0.5 s; release_connection hands the connection back and refuses unsaved work). Load run (1 worker, a model that takes 8 s, 40 questions at once): GET /cities max 29.2 s → 185 ms, 0 errors, slowest question 38 s → 8.2 s.
- **Remaining risk:** Past 8 waiting calls per worker, travelers get the rules' answer instead of waiting; raise the cap with a faster or paid model.


### PERF-003 — N+1 query patterns on list endpoints

| Field | Value |
|---|---|
| Issue ID | PERF-003 |
| Category | Performance & Scalability |
| Severity | Medium |
| Release blocker | No |
| Status | Resolved (#63) |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 4 |

- **Location:** app/modules/admin_stats/router.py:83 (107 queries per call, measured); app/modules/bookings/service.py:144 `to_booking_out` (3 queries per booking); app/modules/landing/service.py:56-88 (2 per template)
- **Current behavior:** Query counts grow with rows: GET /admin/stats 107 queries, GET /landing 12, company bookings 7 for one booking.
- **Expected behavior:** Constant number of queries per list.
- **Evidence:** SQLAlchemy event counter during the audit (see 07_PERFORMANCE_AUDIT.md).
- **Reproduction steps:** Same script.
- **Root cause:** Per-row helper functions.
- **Impact:** Slow pages as data grows; DB load.
- **Recommended fix:** Batch with joins/IN queries; cache stats for a minute.
- **Acceptance criteria:** Query counts independent of row count.
- **Verification method:** Query-count regression tests.

#### Resolution (Phase 4, verified 2026-12-13 on main 93856ce)

- **Pull request(s):** #63
- **What changed:** Booking lists build all rows with three queries (to_booking_outs), landing templates with two, and the admin stats' price check reads live offers once instead of once per offer.
- **Verification:** tests/test_query_counts.py: query counts with one row and with five are equal for the three booking lists, /landing and /admin/stats; on main the booking lists went 7 → 19. Now: /landing 8 queries, /admin/stats 41 (the audit measured 107).
- **Remaining risk:** None found.


### PERF-004 — Frontend ships one 653 kB JavaScript bundle

| Field | Value |
|---|---|
| Issue ID | PERF-004 |
| Category | Performance & Scalability |
| Severity | Low |
| Release blocker | No |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | None |
| Remediation phase | 9 |

- **Location:** frontend build output: dist/assets/index-*.js 652.58 kB (178.91 kB gzip); no React.lazy routes
- **Current behavior:** Travelers download the company portal and admin console code.
- **Expected behavior:** Route-level code splitting.
- **Evidence:** `npm run build` warning: chunks larger than 500 kB.
- **Reproduction steps:** npm run build
- **Root cause:** No lazy loading.
- **Impact:** Slower first load on mobile networks.
- **Recommended fix:** React.lazy for /company/* and /admin/*; cache-busted assets on CloudFront.
- **Acceptance criteria:** Initial JS for the landing page < 250 kB.
- **Verification method:** Build size check in CI.

### PERF-005 — No capacity model for 1,000–10,000 concurrent users

| Field | Value |
|---|---|
| Issue ID | PERF-005 |
| Category | Performance & Scalability |
| Severity | Medium |
| Release blocker | No |
| Status | Open |
| Confidence | Potential risk |
| Effort | Medium |
| Dependencies | QA-004 |
| Remediation phase | 8 |

- **Location:** Architecture (single process, sync DB, local files, no cache)
- **Current behavior:** No load test beyond the local measurement; scaling depends on stateless instances (blocked by AWS-001) and DB connections (DB-006).
- **Expected behavior:** Documented targets and a staging load test at 100 / 1,000 concurrent users; 10,000 needs caching, queues and read replicas.
- **Evidence:** No load-test scripts in the repository.
- **Reproduction steps:** N/A
- **Root cause:** Not done yet.
- **Impact:** Unknown breaking point.
- **Recommended fix:** Write k6 scenarios; run in staging; set autoscaling on CPU and request count.
- **Acceptance criteria:** Report with p95 latency/error rates at each level.
- **Verification method:** Staging load test run (QA-004).
