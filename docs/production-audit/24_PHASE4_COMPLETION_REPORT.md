# 24 — Phase 4 Completion Report

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-13 after Phase 4 at main 93856ce · these documents change no application code.

## Verdict

**Phase 4 is complete for its release blockers.** Nine of its ten issues are resolved and verified (AI-002, AI-006, PERF-002, BE-002, AI-001, AI-003, DB-002, DB-006, PERF-003), including all three blockers (BE-002, PERF-002, AI-001). PERF-001 is partly addressed: the public pages are cached and measured, and a load-test script exists, but its acceptance criterion is a load test **in staging**, so it moves to the Phase 8 gates. Every backend and frontend check passes on main (93856ce).

The phase's measurements found a bigger problem than the audit listed: under load, place questions failed with 500 because the RAG refresh held two database connections per request (AI-006). It was fixed first, then the model cap (PERF-002) was measured on top. No regression in Phases 1–3. The overall recommendation is still **NOT READY**: 18 open release blockers in Phases 5–8.

Phase 5 has not started.

## Timeline

Merged on 2026-12-12 and 2026-12-13 (UTC).

| Step | PR |
|---|---|
| AI-002 short timeout, one retry, circuit breaker | #55 |
| AI-006 RAG index built on save; retrieval only reads | #56 |
| PERF-002 at most 8 model calls per worker; no connection held while the model thinks | #57 |
| BE-002 blocking routes run in threads; only the webhook is async | #58 |
| AI-001 usage counted, daily site-wide limit, admin view | #59 |
| AI-003 model text checked; injection corpus | #60 |
| DB-002 an index on every foreign key | #61 |
| DB-006 pool and statement timeout from settings | #62 |
| PERF-003 fixed query counts on lists | #63 |
| PERF-001 (part) public pages cached; load-test script | #64 |
| Test fix: rate-limit tests hold the clock at a window boundary | #65 |
| Re-audit, integration run repeated, documents updated | #28 (docs) |

## Checks on main 93856ce

| Check | Result |
|---|---|
| Backend tests | 479 passed (399 after Phase 3); coverage 96% |
| ruff check / ruff format --check | Clean |
| alembic upgrade head + alembic check | No new upgrade operations; head is 0018; an empty database upgrades to head |
| pip-audit (requirements.txt, requirements-dev.txt) | No known vulnerabilities |
| Frontend lint, typecheck, unit tests, build | Pass; 21 tests; JS chunk 669.98 kB |
| npm audit (production and all) | 0 vulnerabilities |
| CI on PRs #55–#65 | `test` and `frontend` passed on every PR |

## Measurements

Local, one uvicorn worker, PostgreSQL on the same 2 vCPU machine. "Slow model" = a fake OpenAI-compatible server that answers after 8 s.

| Scenario | Before | After |
|---|---|---|
| 40 place questions at once (slow model): `GET /cities` worst case | 29.2 s | 185 ms (after #56: 15.3 s; after #57: 185 ms) |
| same: errors | 37 × 500 (pool exhausted by the RAG refresh) | 0 |
| same: slowest question | 38.3 s | 8.2 s (8 answered by the model, 32 by the rules at once) |
| 5 scans at once (slow vision model): `GET /health` worst case | 32 s | 7 ms |
| Model outage (3 timeouts): 20 more questions | up to 25 s each | from the rules, < 2 s in total, no network |
| `GET /landing`, 20 clients | 117 req/s, p95 279 ms | ~1,000 req/s, p95 62 ms (cached) |
| `GET /cities` / `/interests` | 354 / 557 req/s | ~1,030 / ~1,036 req/s |
| `POST /auth/login`, 10 clients | 8.4 req/s, p95 1.3 s | same (bcrypt cost 12 by design) |
| Booking list queries, 1 → 5 bookings | 7 → 19 | 7 → 7 |
| `/admin/stats` queries | 107 (audit) | 41, independent of data |

## Acceptance criteria

| Issue | PR | Acceptance criterion | Met | Verified by |
|---|---|---|---|---|
| AI-002 | #55 | During a simulated outage, responses fall back in < 2 s after the breaker opens. | Met | tests/test_llm_resilience.py: simulated outage (3 timeouts, then 20 questions answered by the rules with no network calls in under 2 s), retry and Retry-After cap, no retry for timeouts and 400s, trial call after the pause, embeddings share the breaker. |
| AI-006 | #56 | retrieve() performs no writes; passages unique. | Met | tests/test_ai_vision_rag.py (indexing embeds passages; answering embeds only the question; a question writes nothing). Load run: 40 questions at once, 37 × 500 → 0. Integration run: seed --catalog built 78 passages for 39 places, no duplicates; a question left the passages untouched. |
| PERF-002 | #57 | Ordinary endpoints keep p95 under SLO while AI calls are slow. | Met | tests/test_llm_concurrency.py (10 calls, cap 3: 3 reach the model, 7 turned away in < 0.5 s; release_connection hands the connection back and refuses unsaved work). Load run (1 worker, a model that takes 8 s, 40 questions at once): GET /cities max 29.2 s → 185 ms, 0 errors, slowest question 38 s → 8.2 s. |
| BE-002 | #58 | Concurrent /health latency stays low during a slow scan. | Met | tests/test_no_blocking_async.py. Load run (1 worker, vision model that takes 8 s, 5 scans at once): GET /health max 32 s → 7 ms. |
| AI-001 | #59 | Quotas enforced; usage dashboard exists; models have documented limits. | Met for quotas and the usage view; production models not chosen yet (NVIDIA key pending), so their limits are documented as a launch step | tests/test_ai_usage.py (counts and tokens per feature, failures and skips, the limit answering from the rules, 0 = no cap, counting never breaks an answer, admin endpoint and overview). Browser: usage tab and overview warning. Integration run: usage endpoint 200 (limit 1000, provider host), no rows without a model. |
| AI-003 | #60 | Injection corpus produces no unsafe SQL and no out-of-scope actions. | Met | tests/data/injection_corpus.json (21 attacks on Q&A, chat and search, each with what an obeying model would answer) and tests/test_prompt_injection.py: the fake model obeys every attack and nothing unsafe reaches the traveler or the database; tests/test_ai_safety.py for false alarms (dates, prices) and Arabic digits. |
| DB-002 | #61 | EXPLAIN of the dashboard and booking queries uses indexes. | Met | tests/test_db_indexes.py (none missing; the hot queries use their index with sequential scans turned off). Integration run: 0 foreign keys without an index on the scratch live database. |
| DB-006 | #62 | Documented connection budget; timeouts applied. | Met | tests/test_db_pool.py (pool follows settings, statement_timeout 15s on API connections, a 2 s sleep under a 200 ms timeout is cancelled). Integration run: an API connection reports 15s, pool 5 + 5. |
| PERF-003 | #63 | Query counts independent of row count. | Met | tests/test_query_counts.py: query counts with one row and with five are equal for the three booking lists, /landing and /admin/stats; on main the booking lists went 7 → 19. Now: /landing 8 queries, /admin/stats 41 (the audit measured 107). |
| PERF-001 | #64 (part) | Load test in staging meets the agreed SLO. | Not yet: needs staging (Phase 8) | Local numbers above; scripts.load_test ready for staging |

## Working together

The integration run from Phases 1–3 repeated with Phase 4 checks; both servers on 2 workers, scratch databases migrated from empty.

| Check (live server) | Result |
|---|---|
| Foreign keys without an index | 0 |
| An API connection: statement_timeout, pool | 15s, 5 + 5 |
| Passages built by `seed --catalog` | 78 for 39 places, no duplicates |
| A place question: passages before / answer / after | unchanged / 200 / unchanged |
| `/landing` twice | `Cache-Control: public, max-age=60`; second answer from cache |
| Admin model usage | limit 1000, 0 calls today, provider openrouter.ai; no usage rows without a model |
| Responses with status 500, live and demo | 0 and 0 |

Every Phase 1–3 check gave the same result as in the Phase 3 run, except one the script itself got wrong at first: "tampered scan link" showed 200 because the script replaced the signature's first character with "0", which changes nothing when it already is "0" (1 time in 16). The script now always changes it; the rerun gave 403. The demo seed has one more step (building the passages, AI-006).

## Regressions and gaps found during Phase 4

1. **AI-006 was worse than the audit said (fixed in #56):** measuring PERF-002 showed 37 of 40 concurrent questions answering 500, because `refresh()` opened a second session while the request held its first, exhausting the pool. Fixed before PERF-002 was measured.
2. **Flaky test at a rate-limit window boundary (fixed in #65):** the suite run at 00:00 UTC saw a fixed window restart mid-test. The tests now hold the limiter's clock; app behaviour is unchanged. (A fixed window allows up to twice the limit across a boundary; acceptable for these limits.)
3. **Points checked where the fixes meet:** "busy" and "over the limit" don't trip the breaker; a breaker trial that never got a slot gives the trial back; usage counting can't break an answer; the chat saves the traveler's message after the model answers, so nothing is pending while the connection is released.

## Remaining risks before launch (outside Phase 4)

- Choose production models (the NVIDIA API key is pending; it plugs in through `LLM_BASE_URL` / `LLM_MODEL`) and set `LLM_DAILY_LIMIT` to their plan.
- Run `scripts.load_test` on staging and agree the targets (PERF-001, Phase 8).
- Sign-in throughput is bounded by CPU (bcrypt cost 12): size instances by cores.
- OBS-003 (Phase 5) is largely covered by AI-001; cost in money and export to monitoring remain.

## Issue details

### AI-002 — Model calls have no retry, backoff or circuit breaker

- **Pull request(s):** #55
- **What changed:** Timeout 25 s → 12 s; one retry after a short pause for 429, 502–504 and refused connections (Retry-After honoured up to 2 s), none for timeouts; a per-process circuit breaker opens after 3 provider failures in a row for 30 s (every call answers from the rules at once, no network), then one trial call decides. Bad JSON from a working model doesn't count. All settings in LLM_*.
- **Verification:** tests/test_llm_resilience.py: simulated outage (3 timeouts, then 20 questions answered by the rules with no network calls in under 2 s), retry and Retry-After cap, no retry for timeouts and 400s, trial call after the pause, embeddings share the breaker.
- **Remaining risk:** The breaker is per worker process: each worker learns about an outage after its own 3 failures.

### AI-006 — RAG index refresh runs on the request path

- **Pull request(s):** #56
- **What changed:** retrieve() only reads. The admin's place create and update routes rebuild that place's passages (and vectors) in a background task after the answer; scripts.seed builds the passages; scripts.build_knowledge rebuilds everything and adds vectors. UNIQUE(place_id, position) on knowledge_chunks (migration 0016, duplicates removed). Measuring PERF-002 showed this was the bigger problem: refresh() opened a second session while the request held its first, so 40 questions at once against a slow model gave 37 × 500 (pool exhausted).
- **Verification:** tests/test_ai_vision_rag.py (indexing embeds passages; answering embeds only the question; a question writes nothing). Load run: 40 questions at once, 37 × 500 → 0. Integration run: seed --catalog built 78 passages for 39 places, no duplicates; a question left the passages untouched.
- **Remaining risk:** A place changed outside the admin routes keeps its old passages until it is saved there or scripts.build_knowledge runs (documented).

### PERF-002 — Model calls hold threadpool threads for up to 25 s

- **Pull request(s):** #57
- **What changed:** At most LLM_MAX_CONCURRENT (8) model calls wait on the network at once per worker; a call that can't get a slot within LLM_QUEUE_SECONDS (1 s) answers from the rules. Chat, place Q&A, hotel search and scans end their read-only transaction before calling the model (release_connection), so no database connection is held while it thinks.
- **Verification:** tests/test_llm_concurrency.py (10 calls, cap 3: 3 reach the model, 7 turned away in < 0.5 s; release_connection hands the connection back and refuses unsaved work). Load run (1 worker, a model that takes 8 s, 40 questions at once): GET /cities max 29.2 s → 185 ms, 0 errors, slowest question 38 s → 8.2 s.
- **Remaining risk:** Past 8 waiting calls per worker, travelers get the rules' answer instead of waiting; raise the cap with a faster or paid model.

### BE-002 — Blocking calls inside async endpoints stall the whole worker

- **Pull request(s):** #58
- **What changed:** Scan, company sign-up and licence upload, place images, offer and hotel CSV imports and the AI recognize route are plain def (file saving is sync), so they run in worker threads. The Paymob webhook stays async only to read its body and hands the work to run_in_threadpool. A test fails if any other async route appears.
- **Verification:** tests/test_no_blocking_async.py. Load run (1 worker, vision model that takes 8 s, 5 scans at once): GET /health max 32 s → 7 ms.
- **Remaining risk:** None found.

### AI-001 — No cost control or per-user quota for model calls; free-tier model in production config

- **Pull request(s):** #59
- **What changed:** Every model call is counted in ai_usage (migration 0017) per Cairo day, feature and model: answered, failed, skipped (breaker, busy, over the limit) and tokens. LLM_DAILY_LIMIT (1000; 0 = no cap) caps calls reaching the provider for the whole site; past it every feature answers from its rules until midnight. GET /admin/ai/usage and a "Model usage" tab; the overview warns from 80%. Per-user daily quotas came with SEC-005. The README explains that the free-tier defaults are for development and a demo and what to set before launch.
- **Verification:** tests/test_ai_usage.py (counts and tokens per feature, failures and skips, the limit answering from the rules, 0 = no cap, counting never breaks an answer, admin endpoint and overview). Browser: usage tab and overview warning. Integration run: usage endpoint 200 (limit 1000, provider host), no rows without a model.
- **Remaining risk:** Acceptance deviation by circumstance: production models are not chosen yet (the owner is getting an NVIDIA API key; it plugs in through LLM_BASE_URL and LLM_MODEL). Cost in money isn't computed, only tokens; budget alerts outside the app come with OBS-002/OBS-003.

### AI-003 — Prompt injection can steer AI-written SQL and chat proposals

- **Pull request(s):** #60
- **What changed:** app/ai/safety.py: a place answer, chat reply (and change summary) or search summary with a link, email or phone number the data didn't contain is refused, as is a grounded answer with a number the notes don't have, or an over-long reply; the feature then answers from its rules. Prompts state that text inside the data is information, not instructions. Actions were already constrained (SQL check and read-only user, ids from the data, Keep, label list).
- **Verification:** tests/data/injection_corpus.json (21 attacks on Q&A, chat and search, each with what an obeying model would answer) and tests/test_prompt_injection.py: the fake model obeys every attack and nothing unsafe reaches the traveler or the database; tests/test_ai_safety.py for false alarms (dates, prices) and Arabic digits.
- **Remaining risk:** The checks look at form (links, contacts, numbers), not meaning: a fluent but wrong sentence without numbers can still pass. The corpus should grow with real attempts (AI-004).

### DB-002 — Foreign keys without indexes

- **Pull request(s):** #61
- **What changed:** Migration 0018 adds an index on each of the 19 foreign keys that had none; the models declare them so alembic check agrees. A test fails if a foreign key without an index appears.
- **Verification:** tests/test_db_indexes.py (none missing; the hot queries use their index with sequential scans turned off). Integration run: 0 foreign keys without an index on the scratch live database.
- **Remaining risk:** None found.

### DB-006 — Default connection pool sizing, no statement timeout for normal queries

- **Pull request(s):** #62
- **What changed:** engine_options(): pool from DB_POOL_SIZE / DB_MAX_OVERFLOW (5 + 5 per worker), DB_POOL_TIMEOUT_SECONDS (10), DB_STATEMENT_TIMEOUT_MS (15 s) on every connection, pre-ping and 30-minute recycle; the read-only search engine has 2 + 2. The README has the connection budget (instances × workers × 14 under max_connections).
- **Verification:** tests/test_db_pool.py (pool follows settings, statement_timeout 15s on API connections, a 2 s sleep under a 200 ms timeout is cancelled). Integration run: an API connection reports 15s, pool 5 + 5.
- **Remaining risk:** RDS Proxy is suggested, not set up (Phase 8).

### PERF-003 — N+1 query patterns on list endpoints

- **Pull request(s):** #63
- **What changed:** Booking lists build all rows with three queries (to_booking_outs), landing templates with two, and the admin stats' price check reads live offers once instead of once per offer.
- **Verification:** tests/test_query_counts.py: query counts with one row and with five are equal for the three booking lists, /landing and /admin/stats; on main the booking lists went 7 → 19. Now: /landing 8 queries, /admin/stats 41 (the audit measured 107).
- **Remaining risk:** None found.

### PERF-001 — Single worker measured: ~73 req/s on the landing endpoint, ~6 logins/s

- **Status:** open, partly addressed in #64; see 07_PERFORMANCE_AUDIT.md (Phase 4 progress) for the numbers and what closes it.
