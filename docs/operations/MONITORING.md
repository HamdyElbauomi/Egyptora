# Monitoring (OBS-001, OBS-002, REL-001)

How a problem in production gets noticed before a traveler reports it. The app side is built; the AWS side
(CloudWatch metric filters, alarms, notifications) is set up in Phase 8.

## 1. Error tracking: Sentry

Off until `SENTRY_DSN` is set, for both the API and the worker.

1. Create a free account at sentry.io, then a project of type **FastAPI**.
2. Copy the DSN (Project → Settings → Client Keys) into the environment of the API **and** the worker:
   `SENTRY_DSN=https://...ingest.sentry.io/...`. Never commit it.
3. Set `SENTRY_RELEASE` to the git commit at deploy time (`SENTRY_RELEASE=$(git rev-parse --short HEAD)`), so
   every error says which release it came from.
4. Check: on staging, call a route that fails and see the issue appear, tagged with `request_id`.

What is sent:
- every unexpected error (the ones answered with "quote code <id>", REL-002), with its stack trace;
- every ERROR log line (a job that failed for good, a failed refund...);
- 10% of requests as traces (`SENTRY_TRACES_SAMPLE_RATE=0.1`), so an error shows the request around it.

What is never sent (OBS-004): user details, cookies, request bodies, query strings, local variables, model
prompts and answers, SQL parameters; only a few plain headers. Any email address left in a message is masked.

## 2. Logs

One JSON line per log record on stdout (`LOG_FORMAT=auto` → JSON in production), collected by CloudWatch Logs.
Every line has `time`, `level`, `logger`, `message`, `request_id`.

| Line | Fields | Use |
|---|---|---|
| `"message": "request"` | `method`, `path` (route pattern), `status`, `ms` | 5xx rate, latency per route |
| `"message": "unhandled error"` | `path`, `error` (traceback) | the error a user quotes by code |
| `"event": ...` (business events) | see below | counts and alarms |

## 3. Business events

Written by `app.core.events.event()` on the `egyptora.events` logger. Ids and labels only.

| Event | Fields | When |
|---|---|---|
| `booking.created` / `confirmed` / `rejected` / `paid` / `cancelled` / `cancelled_by_company` / `cancelled_by_admin` / `expired` | `booking_id`, `company_id` | every booking change |
| `payment.succeeded` | `payment_id`, `provider` | a payment went through |
| `payment.failed` | `payment_id`, `provider` | the provider declined |
| `payment.refunded_late` | `payment_id`, `provider` | money came for a closed booking and was refunded |
| `refund.failed` | `payment_id`, `provider` | that refund failed: the admin must refund by hand |
| `ai.fallback` | `feature`, `reason` (`failed` / `skipped`) | the AI answered with its rules instead of the model |
| `job.failed` | `job_id`, `kind`, `error` | a background job (an email...) used up its retries |

## 4. CloudWatch metric filters and alarms (Phase 8)

| Metric (filter pattern) | Alarm suggestion |
|---|---|
| 5xx: `{ $.message = "request" && $.status >= 500 }` | > 5 in 5 minutes |
| Latency: `{ $.message = "request" }`, value `$.ms` | p95 > 2000 ms for 10 minutes |
| `{ $.event = "payment.failed" }` | > 10 in 15 minutes (provider trouble) |
| `{ $.event = "refund.failed" }` | ≥ 1 (someone is owed money) |
| `{ $.event = "ai.fallback" }` | > 50% of model calls in 15 minutes |
| `{ $.event = "job.failed" }` | ≥ 1 |
| Load balancer target health on `/health/ready` | any unhealthy target for 3 minutes |

Alarms notify through SNS (email first). The staging drill for OBS-002: make a route fail repeatedly and check
that the 5xx alarm fires and the error appears in Sentry.
