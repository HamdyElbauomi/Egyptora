<div align="center">

# Egyptora

**An AI travel planner for Egypt: personalized itineraries, a conversational trip editor, monument recognition, and a marketplace where licensed tourism companies compete on price.**

[![CI](https://github.com/HamdyElbauomi/Egyptora/actions/workflows/ci.yml/badge.svg)](https://github.com/HamdyElbauomi/Egyptora/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)

</div>

---

## Overview

Planning a trip in Egypt usually means juggling blogs, booking sites, tour operators and guides. Egyptora turns a few
preferences (interests, budget, trip length, destinations) into a complete day-by-day itinerary. Travelers then refine it
in natural language, learn about monuments by pointing their camera at them, and compare hotel offers from competing
tourism companies.

This repository contains the **backend API** that powers the three Egyptora applications:

| App | Users | Purpose |
| --- | --- | --- |
| Traveler app | Tourists | Plan, edit, scan, search hotels, save and share trips |
| Company portal | Licensed tourism companies | Publish hotel offers, track market position, read reviews |
| Admin console | Egyptora team | Verify companies, manage the catalog, monitor AI quality |

## Features

**AI**

- **Trip planner agent:** builds a full itinerary from preferences and coordinates: near places share a day, the time between stops covers the drive, far places get a day trip, and changing city starts with the journey. It also picks the best hotel offer per night, shown day by day in the trip's Hotels tab.
- **Conversational editing:** travelers change the plan in plain language. Every change comes with an explanation and its cost impact, and can be kept or undone.
- **Monument recognition:** a vision model identifies monuments from a photo and returns verified historical information. Follow-up questions are answered only from that verified source.
- **Natural-language hotel search:** questions like *"4-star in Luxor under 1,500 EGP with free cancellation"* are translated to SQL and run against a read-only view.
- **Review sentiment analysis:** summarizes traveler reviews into positive share and top complaints.

**Marketplace**

- Multiple companies sell the same hotel; travelers see **Lowest** and **Best value** offers side by side.
- A **trust score** blends an admin-verified starting score with traveler ratings as reviews accumulate.
- Companies see their market position and get alerts when a competitor undercuts them.

**Quality loop**

- Every AI search is logged. Failed queries are corrected by an admin and fed back as training examples.
- Low-confidence monument scans are reviewed and relabeled to improve the next model version.

## Architecture

```mermaid
flowchart LR
    T[Traveler app] --> API
    C[Company portal] --> API
    A[Admin console] --> API
    subgraph Backend [FastAPI backend]
        API[REST API /api/v1] --> M[Domain modules]
        M --> AI[AI layer<br/>planner · chat · vision · NL-to-SQL · sentiment]
    end
    M --> DB[(PostgreSQL)]
    AI -. read-only .-> DB
```

- **Modular monolith:** each domain (accounts, trips, places, hotels, offers…) owns its models, schemas and routes.
- **AI behind a stable interface:** every AI capability is a plain function with a mock mode, so the API contract never changes when a model is swapped in.
- **Contract-first:** the OpenAPI spec at `/openapi.json` is the single source of truth for all three front ends.

## Tech stack

| Layer | Technology |
| --- | --- |
| API | FastAPI, Pydantic v2 |
| Database | PostgreSQL 16, SQLAlchemy 2.0, Alembic |
| Auth | JWT (access + refresh tokens) tied to a server-side session: sign-out, password changes and resets end sessions at once; refresh tokens work once and a replayed one ends its session |
| AI | LLM agents, computer vision, NL-to-SQL, sentiment analysis |
| Web app | React 19, Vite, TypeScript, Tailwind CSS, TanStack Query |
| Quality | pytest, Ruff, Vitest, oxlint, GitHub Actions |
| Dev environment | Docker Compose |

## Getting started

**Prerequisites:** Python 3.11+, Docker.

```bash
git clone https://github.com/HamdyElbauomi/Egyptora.git
cd Egyptora

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # Windows: copy .env.example .env

docker compose up -d db
alembic upgrade head
python -m scripts.seed

uvicorn app.main:app --reload
```

**Or run the whole app in containers**, the way it runs on the servers (DEV-001):

```bash
docker compose --profile app up --build                            # http://localhost:8080
docker compose --profile app run --rm migrate python -m scripts.seed   # demo data, once
```

`Dockerfile` builds one image for the API, the job worker and the migration step (the command decides which runs);
`frontend/Dockerfile` builds the web app and serves it with nginx, which passes `/api` to the API. Both images are
built and started in CI (`images` job).

**Releases and rollbacks** (migrations first, then the new API; how to undo either):
[docs/operations/DEPLOY.md](docs/operations/DEPLOY.md). CI applies, undoes and re-applies every migration.

**Production server settings** (REL-003), read by the image's start command:

| Variable | Meaning | Default |
|---|---|---|
| `WEB_CONCURRENCY` | uvicorn worker processes; each has its own database pool (`DB_POOL_SIZE` + `DB_MAX_OVERFLOW`) | `2` |
| `GRACEFUL_TIMEOUT` | on SIGTERM, seconds requests in flight get to finish (new connections are refused at once); give the platform a longer stop timeout, e.g. 30 s | `25` |
| `FORWARDED_ALLOW_IPS` | proxies whose `X-Forwarded-For` is trusted for the client IP (rate limits, logs): the load balancer's network, never `*` when the API is reachable directly | `127.0.0.1` |

**Dependencies are locked** (CQ-002): `requirements.txt` and `requirements-dev.txt` pin every package, with hashes,
so every install (laptop, CI, the Docker image) gets the same versions. The packages we depend on directly, and the
versions we accept, are in `requirements.in` and `requirements-dev.in`. To add or upgrade one, edit the `.in` file
and compile the lock again with [uv](https://docs.astral.sh/uv/) (`pip install uv`):

```bash
uv pip compile requirements.in --universal --python-version 3.11 --generate-hashes -o requirements.txt
uv pip compile requirements-dev.in --universal --python-version 3.11 --generate-hashes -o requirements-dev.txt
```

Dependabot opens weekly pull requests for updates (Python, npm, GitHub Actions); merge them once CI passes.

Interactive API docs: **http://localhost:8000/docs** (development only: with `ENVIRONMENT=prod`, `/docs`, `/redoc` and `/openapi.json` are not served)

Sample accounts (development only, password `egyptora123`; never used on a server, see [Configuration](#configuration)): `admin@egyptora.dev`, `traveler1@egyptora.dev`, `sunrise@egyptora.dev`.

**Web app** (Node 22+), with the API running:

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173 — /api is proxied to :8000
```

See [frontend/README.md](frontend/README.md) for the structure and scripts.

## Configuration

Settings are read from environment variables or `.env`:

| Variable | Description | Default |
| --- | --- | --- |
| `ENVIRONMENT` | `dev`, `test` or `prod`. With `prod` the app refuses to start on development values (see below) | `dev` |
| `DATABASE_URL` | PostgreSQL connection string | local Docker database |
| `READONLY_DATABASE_URL` | The database user AI-written hotel-search SQL runs as; it can only read `hotel_best_price` and `offers` (see below). Required in production | falls back to `DATABASE_URL` outside production |
| `JWT_SECRET` | Secret used to sign tokens | development value |
| `AI_MOCK` | Fixed sample answers for development (today: every scan is the same monument). Refused in production; planning, sentiment, chat, search and Q&A use their rule-based versions when no model answers | `true` |
| `EXPOSE_AI_ROUTES` | Mount the `/api/v1/ai/*` test routes in Swagger, admin-only (refused in production) | `false` |
| `USE_LLM` | Use the language model for chat, hotel search and place Q&A (falls back to the rules on any model error) | `false` |
| `LLM_API_KEY` | API key for the language model provider (never commit it) | — |
| `LLM_BASE_URL` | OpenAI-compatible API address | `https://openrouter.ai/api/v1` |
| `LLM_MODEL` | Model name at that provider | `nvidia/nemotron-3.5-super-vl:free` |
| `LLM_TIMEOUT_SECONDS` | Longest wait for one model answer; then the rule-based version answers (AI-002) | `12` |
| `LLM_RETRIES` | Extra tries after a 429, 502–504 or refused connection (a timeout is not retried) | `1` |
| `LLM_BREAKER_FAILURES` / `LLM_BREAKER_SECONDS` | After this many provider failures in a row, skip the model for this long and answer with the rules at once | `3` / `30` |
| `LLM_MAX_CONCURRENT` / `LLM_QUEUE_SECONDS` | Model calls running at once per worker; a request that can't get a slot within this time answers with the rules, so slow models can't take every worker thread (PERF-002) | `8` / `1` |
| `LLM_DAILY_LIMIT` | Model calls per day for the whole site (Cairo day); past it the rules answer until midnight. 0 = no cap. Size it to the provider's plan (AI-001) | `1000` |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | Database connections per worker process (DB-006); see Connection budget | `5` / `5` |
| `DB_POOL_TIMEOUT_SECONDS` | Longest wait for a free connection before the request fails | `10` |
| `DB_STATEMENT_TIMEOUT_MS` | Any API query running longer is cancelled (0 = no limit) | `15000` |
| `PUBLIC_CACHE_SECONDS` | How long each worker keeps `/landing`, `/cities` and `/interests` (also sent as `Cache-Control` for a CDN); admin and company changes clear it at once on that worker. 0 = off | `60` |
| `LOG_LEVEL` / `LOG_FORMAT` | App logs on stdout; `auto` = JSON lines in production, readable text elsewhere (OBS-001) | `INFO` / `auto` |
| `LLM_PRICES` | Model prices for the cost estimate on the admin's usage page, JSON `{"model id": [input, output]}` in US dollars per million tokens (OBS-003) | `{}` (no estimate) |
| `SENTRY_DSN` / `SENTRY_RELEASE` / `SENTRY_TRACES_SAMPLE_RATE` | Error tracking, off when the DSN is empty; see docs/operations/MONITORING.md (OBS-002) | empty / empty / `0.1` |
| `WORKER_POLL_SECONDS` | How often an idle job worker looks for work (REL-005) | `2` |
| `JOB_RETENTION_DAYS` / `NL_QUERY_RETENTION_DAYS` | Finished jobs / stored hotel-search questions are deleted after this many days (daily clean-up job) | `14` / `90` |
| `RETENTION_CHAT_DAYS`, `RETENTION_SCAN_DAYS`, `RETENTION_BOOKING_DAYS`, `RETENTION_AUDIT_DAYS`, `RETENTION_UNCONFIRMED_ACCOUNT_DAYS`, `RETENTION_SESSION_DAYS` | How long each kind of data is kept (PRIV-004, the periods in the privacy policy); applied by the daily clean-up job | 365, 365, 1825, 730, 30, 30 |
| `PAYMENT_PROVIDER` | `fake` (test card page, no real money) or `paymob` (needs all four `PAYMOB_` keys, or the app won't start) | `fake` |
| `DEMO_MODE` | A public demo: production settings with fake payments and sample data | `false` |

With `ENVIRONMENT=prod`, startup stops with a list of every setting to fix when any of these is true:

- `JWT_SECRET` is the development value or shorter than 32 characters (make one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- `AI_MOCK` or `EXPOSE_AI_ROUTES` is `true`
- `DATABASE_URL` has no password or the development password
- `READONLY_DATABASE_URL` is missing, or uses the same user as `DATABASE_URL`
- `RATE_LIMITS_ENABLED` is `false`
- `SMTP_HOST` is missing (confirmation and password reset emails must really be sent)
- `CORS_ORIGINS`, `FRONTEND_URL` or `PUBLIC_API_URL` is not an `https://` address, or points at localhost (`CORS_ORIGINS` must not be `*`)
- `PAYMENT_PROVIDER` is `fake` and `DEMO_MODE` is not `true`

In every environment, `PAYMENT_PROVIDER=paymob` with a missing `PAYMOB_` key, or together with `DEMO_MODE=true`, stops startup too.

Going from the demo to real bookings: set `DEMO_MODE=false`, `PAYMENT_PROVIDER=paymob` and the four `PAYMOB_` keys, and start on a new database, so the demo's hotels, companies and test bookings stay in the demo.

The Paymob adapter is checked against Paymob's published documentation (`tests/test_paymob_contract.py`), not yet against a live Paymob account. Before taking real money, run one payment, one declined card and one refund with Paymob test keys. In Paymob's dashboard, the transaction processed callback is `https://<api>/api/v1/payments/paymob/webhook`; the app also sends it with every payment. A signed callback whose amount or currency differs from the payment is logged and changes nothing.

### Catalog, sample data and the first admin on a server

The seed has two parts:

- **Catalog** — real reference data, no accounts: cities, interests, places with verified info, hotel-search training examples and the landing page's ready-made trips. `python -m scripts.seed --catalog` seeds only this, in any environment.
- **Sample data** — fake: travelers, companies, an admin, hotels with made-up names, offers, a sample trip and a finished paid stay to review. `python -m scripts.seed` seeds the catalog plus this.

Sample accounts get the development password only when `ENVIRONMENT` is `dev` or `test`. With `ENVIRONMENT=prod`, the full seed is refused unless `DEMO_MODE=true`; on a demo server it needs `SEED_PASSWORD` (12+ characters, set only for that command) and seeds no admin.

Create a server's admin with a password only you know:

```bash
ADMIN_EMAIL=you@example.com python -m scripts.create_admin     # asks for the password, hidden, twice
```

`ADMIN_PASSWORD` can be set instead of typing it (for example from AWS Secrets Manager). The command refuses an existing email, a password under 12 characters, and the development password.

### The read-only database user for hotel search

Hotel search turns a question into SQL (written by the model, or by the rules). That SQL is parsed and checked
(one SELECT on `hotel_best_price` and `offers`, known functions only), and then runs as a separate database user
that can read those two relations and nothing else, in read-only transactions limited to 3 seconds.

```bash
# READONLY_DATABASE_URL must already be set (the role doesn't have to exist yet), e.g.
# postgresql+psycopg://egyptora_ai_readonly:<password>@<host>:5432/<database>
READONLY_ROLE_PASSWORD=<the same password> python -m scripts.create_readonly_role
```

It connects with `DATABASE_URL`, which must be allowed to create roles (the database owner in the Docker setup, the
master user on RDS). It is safe to run again, and must be run again after a migration that recreates
`hotel_best_price` (a recreated view loses its grants).

Setting up a server, after the settings above are in place:

| Step | Live site | Demo site (`DEMO_MODE=true`) |
| --- | --- | --- |
| 1 | `alembic upgrade head` | `alembic upgrade head` |
| 2 | `READONLY_ROLE_PASSWORD=... python -m scripts.create_readonly_role` | same |
| 3 | `python -m scripts.seed --catalog` | `SEED_PASSWORD=... python -m scripts.seed` |
| 4 | `ADMIN_EMAIL=... python -m scripts.create_admin` | `ADMIN_EMAIL=... python -m scripts.create_admin` |
| 5 | `python -m scripts.build_knowledge` adds embeddings to the passages the seed built, for search by meaning (without it, place Q&A and the chat match words). Run it again after editing places outside the admin console | same |

### Email confirmation and password reset

After signing up, travelers and companies get an email with a link to confirm their address. They can use the
app right away, but a traveler must confirm before booking, and the admin can approve a company only once its
email is confirmed. A banner offers to send the link again. Accounts created before this existed count as
confirmed; seeded sample accounts and admins made with `create_admin` are confirmed.

"Forgot your password?" on the sign-in page sends a reset link. The answer is the same whether or not the email
has an account, at most 3 emails per address per hour. Links are single-use, stored only as hashes, and expire
(confirmation 48 hours, reset 30 minutes). Without `SMTP_HOST` (development), emails and their links are printed
in the API console; production requires `SMTP_HOST` and never logs an email's text.

### AI models and their cost

Chat, hotel search, place questions, scans and embeddings call one OpenAI-compatible provider (`LLM_BASE_URL`,
`LLM_MODEL`, `LLM_VISION_MODEL`, `EMBEDDING_MODEL`); switching provider is a settings change. The defaults are
free-tier models on OpenRouter, which allow only a small number of requests a day: fine for development and a
demo, not for real traffic. Before launch, pick models with a paid plan (or your own deployment) and set
`LLM_DAILY_LIMIT` to what that plan allows. Limits that apply:

- per traveler: daily quotas on chat, hotel search, place questions and scans (see Rate limits);
- whole site: `LLM_DAILY_LIMIT` calls a day; past it, and whenever the provider is down or busy, every feature
  answers with its rule-based version, so the app keeps working;
- every call is counted per day and feature, with tokens, in the admin console (AI quality → Model usage); the
  overview warns from 80% of the daily limit.

### Background jobs

Run the job worker next to the API, as its own process (one is enough; more are safe):

```bash
python -m scripts.worker
```

It runs the `jobs` table: periodic work (expire overdue bookings every 15 minutes, a daily clean-up of old jobs
and stored search questions) and work queued by the API. A failing job is retried with growing pauses
(30 s, 2 min, 8 min...) and, after its last attempt, kept as `failed` with its error. On SIGTERM or Ctrl+C it
finishes the job in hand and stops. New jobs are added in `app/jobs.py`.

With `SMTP_HOST` set, emails go through this queue: a request only adds an `email.send` job, so it never waits
for the mail server. An email that still fails after its retries (about 45 minutes) shows on the admin overview,
where it can be retried or dismissed. Without the worker running, emails wait in the queue (the overview warns
after 5 minutes).

### Monitoring

Errors go to Sentry when `SENTRY_DSN` is set (API and worker), and business events (`booking.paid`,
`payment.failed`, `ai.fallback`...) are log lines CloudWatch can count. What is sent, the event list and the
suggested alarms: [docs/operations/MONITORING.md](docs/operations/MONITORING.md).

### Policies and consent

The privacy policy, terms of service and booking/refund policy are pages in the frontend (/privacy, /terms,
/refunds; drafts until a lawyer reviews them; contact egyptora1@gmail.com). Signing up requires accepting the
terms and privacy policy, and each booking request the booking policy; the version and time are stored in
`consents` (PRIV-001). When a text changes, bump its version in `frontend/src/features/legal/content.tsx` and
`app/core/legal.py` together: signed-in users are then asked to accept the new version.

Travelers can turn the AI off in Account & privacy (`users.ai_enabled`, PRIV-003): the model client then refuses
every call made in their requests, so nothing they write or photograph reaches the provider and each feature
answers with its rules. Each AI feature shows a short note saying what is sent.

### Activity log (audit trail)

Admin and company actions are recorded in `audit_events` (SEC-014): who, what, on which record, and the values
before and after for the important ones (company approval/suspension, offer flags and price changes, booking
decisions and staff cancellations, refunds, search SQL fixes, background job retries). Every other successful
admin or company change gets a row too. Rows can't be changed or deleted (a database trigger refuses it). The
admin reads them in Admin → Activity log.

### Health checks

- `GET /health`: liveness, the process answers (`{"status": "ok"}`). Use it to decide whether to restart a container.
- `GET /health/ready`: readiness, the database answers and its schema is at this code's migration head; `503` with
  `{"database": "down" | "ok", "migrations": "not at head" | "ok"}` otherwise. Point the load balancer here, so an
  instance with no database, or a new release whose `alembic upgrade head` hasn't run yet, gets no traffic.

### Logs and request ids

Every request gets an id: the caller's `X-Request-ID` if it sends a sensible one, otherwise a new one. It comes
back in the `X-Request-ID` header and is in every log line written while the request runs, plus one `request`
line when it ends (method, path without the query string, status, milliseconds). In production the lines are
JSON, ready for CloudWatch. uvicorn's own access log is switched off: it would print raw paths and query strings
(share tokens, searches) as text.

An error no route expected is logged once with its traceback and answered with a JSON 500
(`{"detail": "...quote code <id>", "request_id": "<id>"}`); the error's own message never reaches the caller.

### Performance and load testing

Measured locally (2 vCPU container, PostgreSQL on the same machine, 20 clients, `python -m scripts.load_test`):

| Endpoint | 1 worker, before PERF-001 | 1 worker, now |
|---|---|---|
| `GET /landing` | 117 req/s, p95 279 ms | ~1,000 req/s, p95 62 ms (cached; the load generator is the limit) |
| `GET /cities`, `GET /interests` | 354 / 557 req/s | ~1,000 req/s (cached) |
| `GET /hotels` | 222 req/s, p95 145 ms | same (not cached: filters vary) |
| `POST /auth/login` | 8 req/s, p95 1.3 s | same |

Sign-in is slow on purpose: bcrypt with cost 12 takes about a quarter of a second of CPU per attempt, which is
what makes stolen password hashes hard to crack. Capacity for it grows with CPU cores (about 4 sign-ins per
second per core), not with workers on the same core. Run one uvicorn worker per vCPU.

Before launch, run the same script against staging from a machine near it, one endpoint at a time, and compare
with the targets you agree on (a reasonable start: p95 under 300 ms for public pages and searches, under 1.5 s
for sign-in, no errors). Never run it against production.

### Connection budget

Each API worker process opens at most `DB_POOL_SIZE + DB_MAX_OVERFLOW` connections (10 by default) plus 4 for
the hotel search's read-only user. Keep `instances × workers per instance × 14` (plus a few for migrations and
scripts) under the database's `max_connections` (`SHOW max_connections;`; on RDS it depends on the instance size).
Example: 2 instances × 2 workers × 14 = 56. Lower the pool, or put RDS Proxy in front, if that doesn't fit.
AI requests give their connection back while the model answers (PERF-002), so a small pool goes a long way.

### Booking deadlines

A company has 24 hours to confirm or reject a request, and the traveler has 24 hours to pay once it is confirmed.
No payment is taken after the check-in day (Egypt time). A booking past its deadline becomes `expired`: nothing
is charged, the room is free again and both sides get an email. Bookings are expired whenever bookings are shown or
changed, and by `python -m scripts.expire_bookings`, which a scheduler should run every 15 minutes or so (cron, or an
EventBridge schedule on AWS) so the emails go out on time when nobody is using the site.

### Sessions

Each sign-in starts a session stored in `user_sessions`; every access and refresh token carries its id, and every
request checks that the session is still active. Signing out ends the session at once, on every server worker.
"Sign out on all devices" (`POST /auth/logout-all`) ends all of them. Changing the password signs out the other
devices; resetting it signs out all of them. A refresh token works once and is swapped for a new pair; if an old
one comes back later (a copied token), the session ends for both copies. Two tabs refreshing at the same moment
are fine: tabs share one session and pick up each other's new tokens. Sessions last as long as the refresh token
(`REFRESH_TOKEN_DAYS`, 14 days by default); old rows are deleted now and then at sign-in. Tokens issued before this existed
are refused, so everyone signs in once after the upgrade.

### Rate limits

Every limit is in `LIMITS` in `app/core/rate_limit.py`. Over a limit the API answers **429** with a `Retry-After`
header and a message saying when to try again. Counters are kept in PostgreSQL (`rate_limit_hits`, hashed keys,
no IPs or emails stored), so all workers and servers share them.

| Limit | Allowed | Counted per |
| --- | --- | --- |
| `login` | 100 per minute | IP |
| `register` | 200 per hour | IP |
| `company-register` | 5 per hour | IP |
| `refresh` | 300 per minute | IP |
| `email-link` | 200 per hour | IP |
| `password-forgot` | 10 per hour | IP |
| `chat` | 20 per minute | user |
| `chat-daily` | 300 per day | user |
| `hotel-search` | 20 per minute | user |
| `hotel-search-daily` | 300 per day | user |
| `scan` | 10 per minute | user |
| `scan-daily` | 100 per day | user |
| `place-question` | 20 per minute | user |
| `place-question-daily` | 300 per day | user |
| `trip-plan` | 10 per minute | user |
| `trip-plan-daily` | 100 per day | user |
| `booking` | 10 per hour | user |
| `review` | 10 per hour | user |
| `password-change` | 5 per hour | user |
| `verify-email-resend` | 5 per hour | user |
| `company-documents` | 10 per hour | user |
| wrong passwords for one account | 10 per 15 minutes, then that account can't sign in until the window ends | email |

`RATE_LIMITS_ENABLED=false` turns them off (the tests do); production refuses that. Behind a load balancer, run
uvicorn with `--proxy-headers --forwarded-allow-ips=<the balancer's addresses>` so limits see the traveler's IP.

### Uploaded files

Uploads are stored under `UPLOAD_DIR` (`STORAGE_BACKEND=local`, the default) or in a private S3 bucket
(`STORAGE_BACKEND=s3` with `S3_BUCKET`, on AWS; the task's IAM role gives access). Only place photos (`places/`) are public, at `/uploads/places/...`.
Company licences and travelers' scan photos are private: the API sends them only to the owner and admins, as a
signed link (`/api/v1/files/...?expires=...&signature=...`) that works without a login header and expires after
15 to 30 minutes. A new upload folder is private unless it is added to `PUBLIC_FOLDERS` in `app/core/storage.py`.

## Project structure

```
app/
├── core/          configuration, database, security, shared dependencies
├── ai/            planner, chat agent, recognizer, place Q&A, NL-to-SQL, sentiment
├── modules/
│   ├── accounts/      users and authentication
│   ├── companies/     companies, reviews, trust score
│   ├── catalog/       cities and interests
│   ├── trips/         trips, days, items, generation
│   ├── chat/          conversational trip editing
│   ├── sharing/       summaries and share links
│   ├── places/        places, images, monument scans
│   ├── hotels/        hotels and natural-language search
│   ├── offers/        offers, ranking, price alerts
│   ├── ai_quality/    query logs and training examples
│   └── admin_stats/   platform overview
└── main.py        application entry point
frontend/          web app for travelers, companies and admins (React + Vite)
migrations/        Alembic migrations
scripts/           seed data and database setup
tests/             test suite
```

## Testing

```bash
pytest                              # test suite: drops and rebuilds the egyptora_test database
ruff check . && ruff format --check .
alembic check                       # models and migrations are in sync

cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

CI (`.github/workflows/ci.yml`) runs on every pull request and every push to main (DEV-002):

| Job | What it checks |
|---|---|
| `test` | ruff, migrations apply and match the models, the test suite with coverage of at least 94% (including every migration up, down and up again) |
| `frontend` | lint, types, unit tests, production build |
| `security` | `pip-audit` on the lock file and `npm audit` on what ships to browsers: known vulnerabilities fail the build |
| `images` | builds the API and web images, starts the whole app from them and smoke-tests it, stops it gracefully, scans both images with Trivy (fixable high/critical); on main, publishes them to GitHub Container Registry as `ghcr.io/<owner>/egyptora-api:<commit>` and `egyptora-web:<commit>` |

Deploying to staging from main is added with AWS (Phase 8).

The tests use `TEST_DATABASE_URL` (default: `egyptora_test` on the local Docker database) and never `DATABASE_URL`. They refuse to start unless the database name ends with `_test`, because each run drops every table.

## Status

Under active development as a graduation project at the Faculty of Engineering, Mansoura University.
All 92 product endpoints are implemented and tested, and the web app covers all three interfaces
(traveler, company portal, admin). Trip planning and review sentiment run on rule-based versions in every
environment; chat, hotel search, place Q&A and monument recognition use a model when `USE_LLM=true`, and
otherwise their rule-based versions (recognition answers "not sure"). All of them sit behind fixed contracts in
`app/ai/`; the trained models and LLM agents are the next phase.
