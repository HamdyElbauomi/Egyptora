# 01 — Architecture Review

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-11-30 after Phase 1 at main a4fde09 · these documents change no application code.

**Score: 68 / 100.** Clear modular monolith (app/modules/*, app/ai/*), one module per domain, typed API contract shared with the frontend (openapi-fetch). Loses points for local-disk uploads (AWS-001), AI calls on the request path (PERF-002, AI-006) and no background worker (REL-005).

## System today

```mermaid
flowchart LR
  B[Browser SPA<br/>React 19 + Vite] -->|/api/v1, Bearer JWT| A[FastAPI app<br/>one process, sync SQLAlchemy]
  B -->|/uploads/*| A
  A --> P[(PostgreSQL 16<br/>28 tables + 1 view)]
  A --> D[[Local disk<br/>UPLOAD_DIR]]
  A -->|HTTPS, sync httpx| L[OpenRouter<br/>chat + vision + embeddings]
  A -->|SMTP, sync| M[Mail server<br/>or log only]
  A -->|HTTPS| Y[Paymob<br/>or Fake provider]
  Y -->|webhook HMAC| A
```

- **Shape:** modular monolith. `app/modules/<domain>/` holds models, schemas, service and routers per domain (accounts, catalog, places, trips, chat, sharing, companies, offers, hotels, bookings, payments, landing, admin_stats, ai_quality). `app/ai/` holds the AI pieces, each with a rules fallback. `app/core/` holds config, database, security, storage and mailer.
- **API:** 113 routes under `/api/v1` (14 public, 30 traveler, 25 company, 40 admin, 4 any signed-in user; parsed from the routers during the audit). OpenAPI is the contract; the frontend types are generated from it.
- **Frontend:** single SPA for three roles (traveler, company portal, admin console), TanStack Query for server state, tokens in localStorage, same-origin `/api` calls (Vite proxy in development).
- **Data:** PostgreSQL via SQLAlchemy 2.1 and Alembic (migrations 0001–0006). A view `hotel_best_price` feeds hotel search. RAG passages and vectors are stored as JSON in `knowledge_chunks`.
- **AI:** synchronous calls to OpenRouter from inside request handlers (`app/ai/llm.py`); hotel search turns questions into SQL checked by `check_sql` and run on a second engine.
- **Payments:** provider interface with a fake provider (default) and Paymob; booking becomes `paid` when the provider confirms.

## Strengths

- Clear module boundaries and naming; each route documents why it exists and what comes next.
- One contract (OpenAPI) shared by backend and frontend; typed end to end.
- Graceful degradation: every AI feature works without a model.
- Business snapshots (booking price and policy) avoid rewriting history when offers change.

## Architectural risks

| Risk | Why it matters | Issues |
|---|---|---|
| Stateful instance (uploads on local disk) | Cannot run more than one instance or survive a redeploy | AWS-001, SEC-006 |
| Slow external calls on request threads / event loop | One slow model or SMTP server stalls the API | BE-002, PERF-002, BE-005, AI-002 |
| No background worker | Expiry, retries, re-indexing and retention have nowhere to run | REL-005, BL-002, AI-006, PRIV-004 |
| Environment-blind configuration | Dev defaults (fake payments, known JWT secret, open AI routes) reach prod silently | SEC-001, SEC-002, DEV-004 |
| AI-generated SQL on the main database role | Guard bypass reads any table | SEC-004, AI-003 |
| No observability layer | Failures invisible | OBS-001, OBS-002 |
| No deployment artefacts | Nothing to deploy | DEV-001, AWS-007 |

## Target shape on AWS (recommendation)

```mermaid
flowchart LR
  U[Users] --> CF[CloudFront + WAF<br/>SPA from S3, /api and /uploads behaviours]
  CF --> S3W[(S3: SPA build)]
  CF --> ALB[ALB]
  ALB --> ECS[ECS Fargate: API tasks x2+]
  ECS --> RDS[(RDS PostgreSQL 16<br/>Multi-AZ, PITR)]
  ECS --> S3U[(S3: public images / private documents)]
  ECS --> SQS[SQS queue]
  SQS --> W[ECS worker: email, expiry, re-index, retention]
  W --> SES[SES]
  ECS --> SM[Secrets Manager]
  ECS --> CW[CloudWatch logs, metrics, alarms]
```

The application code stays a modular monolith; only storage, background work, configuration and the edge change. Details and checklists: 15_AWS_DEPLOYMENT_READINESS.md.
