# 16 — Master Issue Tracker

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

95 issues, 36 release blockers. After Phase 7: 56 resolved, 39 open, 14 open release blockers (after Phase 6: 53 resolved, 14 open release blockers; after Phase 5: 45, 16; after Phase 4: 36, 18; after Phase 3: 27, 21; after Phase 2: 17, 24; after Phase 1: 7, 29). FE-004 was resolved together with SEC-007. BE-009 is resolved within the owner decision of 2026-12-12 (no real payments at launch). PERF-001 is partly addressed (#64); it closes with the staging load test in Phase 8. OBS-002 is done in the app (#72); it closes when its alarm fires in staging (Phase 8). PRIV-003 has its disclosure and opt-out (#80); it closes when the production AI provider's terms are reviewed. DEV-001, DEV-002, DEV-004 and REL-003 are done in the app and CI (Phase 7); they close when the images run, deploy and roll over in staging (Phase 8). AI-008 and SEC-017 were added by the Phase 1 re-audit (2026-11-30). Sorted by severity, then blockers first. Full details for each ID are in the category file named by its prefix (BE → 02, FE → 03, SEC → 04, DB → 05, AI → 06, PERF → 07, BL → 08, QA → 09, REL → 10, OBS → 11, CQ → 12, DEV → 13, PRIV → 14, AWS → 15).

Confidence values: **Confirmed** (reproduced or read directly in code), **Potential risk** (code path shows the risk, not reproduced), **Could not verify** (needs access the audit did not have).

| Issue ID | Category | Title | Severity | Release Blocker | Confidence | Effort | Dependencies | Status |
|---|---|---|---|---|---|---|---|---|
| SEC-001 | Security | Fake payment provider is the default and the silent fallback | Critical | Yes | Confirmed | Small | SEC-002 | Resolved (#30) |
| SEC-002 | Security | No production settings validation: default JWT secret, AI mock, exposed AI routes | Critical | Yes | Confirmed | Small | None | Resolved (#29) |
| AI-001 | AI / ML | No cost control or per-user quota for model calls; free-tier model in production config | High | Yes | Confirmed | Medium | SEC-003, SEC-005 | Resolved (#59) |
| AI-008 | AI / ML | With production AI settings, trip planning and review analysis return 500 | High | Yes | Confirmed | Small | SEC-002 | Resolved (#36) |
| AWS-001 | AWS Deployment Readiness | Uploads stored on the local filesystem (not stateless) | High | Yes | Confirmed | Medium | SEC-006 | Open |
| AWS-002 | AWS Deployment Readiness | Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned | High | Yes | Confirmed | Medium | AWS-007 | Open |
| AWS-003 | AWS Deployment Readiness | Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF | High | Yes | Confirmed | Medium | AWS-007 | Open |
| AWS-005 | AWS Deployment Readiness | Secrets management | High | Yes | Confirmed | Small | SEC-002 | Open |
| BE-001 | Backend | Unbounded inputs reach length-limited columns or bcrypt, producing HTTP 500 | High | Yes | Confirmed | Small | None | Resolved (#34) |
| BE-002 | Backend | Blocking calls inside async endpoints stall the whole worker | High | Yes | Confirmed | Small | PERF-002 | Resolved (#58) |
| BE-009 | Backend | Paymob integration not verified against Paymob (only a mocked API) | High | Yes | Could not verify | Medium | SEC-001 | Resolved (#47) |
| BL-001 | Business Logic | Anyone can post unlimited reviews and move a company's trust score | High | Yes | Confirmed | Small | None | Resolved (#40) |
| DB-001 | Database | Running the test suite against a non-test database drops all its tables | High | Yes | Confirmed | Small | None | Resolved (#35) |
| DB-005 | Database | Backup, restore and retention not defined | High | Yes | Confirmed | Medium | AWS-002 | Open |
| DEV-001 | DevOps / CI-CD | No Dockerfile or production build for the API and frontend | High | Yes | Confirmed | Medium | CQ-002 | Open (image built, migrated and smoke-tested in CI in #90; staging run in Phase 8) |
| OBS-001 | Observability | Logging is not configured; no structured logs or request ids | High | Yes | Confirmed | Small | None | Resolved (#66, #75) |
| OBS-002 | Observability | No error tracking, metrics or alerting | High | Yes | Confirmed | Medium | OBS-001 | Open (app side in #72; staging alarm drill in Phase 8) |
| PERF-002 | Performance & Scalability | Model calls hold threadpool threads for up to 25 s | High | Yes | Confirmed | Medium | BE-002, AI-002 | Resolved (#57) |
| PRIV-001 | Privacy & Compliance | No privacy policy, terms of service, cookie/consent or refund policy pages | High | Yes | Confirmed | Medium | None | Resolved (#79) |
| PRIV-002 | Privacy & Compliance | No account deletion or data export | High | Yes | Confirmed | Medium | DB-004 | Resolved (#77) |
| PRIV-003 | Privacy & Compliance | User content is sent to a third-party AI provider on free-tier models | High | Yes | Confirmed | Small | AI-001, PRIV-001 | Open (disclosure and opt-out in #80; provider terms review when the production model is chosen) |
| SEC-003 | Security | Internal AI endpoints are public and unauthenticated | High | Yes | Confirmed | Small | SEC-002 | Resolved (#33) |
| SEC-004 | Security | NL-to-SQL guard can be bypassed to read other tables (comma joins, quoted names) | High | Yes | Confirmed | Medium | AI-003 | Resolved (#37) |
| SEC-005 | Security | No rate limiting or brute-force protection anywhere | High | Yes | Confirmed | Medium | AWS-004 | Resolved (#39) |
| SEC-006 | Security | Company license documents and traveler scan photos are publicly readable | High | Yes | Confirmed | Medium | AWS-001 | Resolved (#38) |
| SEC-010 | Security | Seed script creates an admin with a published password; no safe first-admin bootstrap | High | Yes | Confirmed | Small | SEC-002 | Resolved (#31, #32) |
| AWS-004 | AWS Deployment Readiness | Compute: container service, autoscaling and health checks | Medium | Yes | Confirmed | Medium | DEV-001, REL-001 | Open |
| AWS-006 | AWS Deployment Readiness | Email sending service (SES) and domain authentication | Medium | Yes | Confirmed | Small | REL-004 | Open |
| AWS-007 | AWS Deployment Readiness | No Infrastructure as Code, IAM least-privilege or cost plan | Medium | Yes | Confirmed | Large | None | Open |
| AWS-008 | AWS Deployment Readiness | Monitoring and logs in AWS | Medium | Yes | Confirmed | Small | OBS-001, OBS-002 | Open |
| BE-008 | Backend | Paymob callback does not verify amount and currency | Medium | Yes | Confirmed | Small | BE-009 | Resolved (#47) |
| BL-002 | Business Logic | Bookings never expire; payment allowed after the stay date | Medium | Yes | Confirmed | Medium | REL-005 | Resolved (#50, #51) |
| DEV-004 | DevOps / CI-CD | No environment separation (dev/staging/prod configuration) | Medium | Yes | Confirmed | Small | SEC-002 | Open (environments and settings checks in #95; staging and prod settings from Secrets Manager in Phase 8) |
| QA-001 | Testing | No end-to-end tests in CI for the main journeys | Medium | Yes | Confirmed | Medium | None | Open |
| REL-001 | Reliability | Health check does not check the database or dependencies | Medium | Yes | Confirmed | Small | None | Resolved (#68) |
| SEC-013 | Security | No email verification and no password reset | Medium | Yes | Confirmed | Medium | REL-004 | Resolved (#41) |
| AI-002 | AI / ML | Model calls have no retry, backoff or circuit breaker | Medium | No | Confirmed | Small | PERF-002 | Resolved (#55) |
| AI-003 | AI / ML | Prompt injection can steer AI-written SQL and chat proposals | Medium | No | Potential risk | Medium | SEC-004 | Resolved (#60) |
| AI-004 | AI / ML | No evaluation set for AI quality (search, chat, Q&A, recognition, RAG) | Medium | No | Confirmed | Medium | None | Open |
| AI-006 | AI / ML | RAG index refresh runs on the request path | Medium | No | Confirmed | Small | None | Resolved (#56) |
| BE-003 | Backend | Booking status changes are not protected against concurrent updates | Medium | No | Potential risk | Medium | None | Resolved (#48) |
| BE-004 | Backend | No idempotency for booking creation and payment start | Medium | No | Confirmed | Small | None | Resolved (#49) |
| BE-005 | Backend | Emails are sent synchronously inside the request | Medium | No | Confirmed | Medium | REL-004 | Resolved (#71) |
| BL-003 | Business Logic | No company-side cancellation, no admin intervention on bookings | Medium | No | Confirmed | Medium | SEC-014 | Resolved (#51) |
| BL-004 | Business Logic | Trip cost shown 'per person' counts a whole room per night | Medium | No | Confirmed | Small | None | Resolved (#53) |
| CQ-002 | Code Quality | Dependencies are unpinned | Medium | No | Confirmed | Small | DEV-001 | Resolved (#86) |
| DB-002 | Database | Foreign keys without indexes | Medium | No | Confirmed | Small | None | Resolved (#61) |
| DB-003 | Database | Business rules exist only in Pydantic, not in the database | Medium | No | Confirmed | Small | None | Open |
| DB-004 | Database | Deleting a user cascades away payments and bookings (financial records) | Medium | No | Confirmed | Small | PRIV-002 | Resolved (#76) |
| DEV-002 | DevOps / CI-CD | CI has no deployment, image build or security scanning stages | Medium | No | Confirmed | Medium | DEV-001 | Open (build, scan and publish in #97, #98; staging deploy in Phase 8) |
| DEV-003 | DevOps / CI-CD | Migrations are run by hand; no rollback procedure | Medium | No | Confirmed | Small | DEV-002 | Resolved (#90, #96) |
| FE-001 | Frontend | Text colour contrast below WCAG AA on several screens | Medium | No | Confirmed | Small | None | Open |
| FE-002 | Frontend | English-only interface for an Egyptian/Arabic audience | Medium | No | Confirmed | Large | None | Open |
| OBS-003 | Observability | AI usage and cost are not recorded | Medium | No | Confirmed | Small | AI-001 | Resolved (#73) |
| OBS-004 | Observability | Personal data in logs | Medium | No | Confirmed | Small | PRIV-001 | Resolved (#69, #75) |
| PERF-001 | Performance & Scalability | Single worker measured: ~73 req/s on the landing endpoint, ~6 logins/s | Medium | No | Confirmed | Medium | QA-004 | Open (partly addressed in #64; staging load test in Phase 8) |
| PERF-003 | Performance & Scalability | N+1 query patterns on list endpoints | Medium | No | Confirmed | Small | None | Resolved (#63) |
| PERF-005 | Performance & Scalability | No capacity model for 1,000–10,000 concurrent users | Medium | No | Potential risk | Medium | QA-004 | Open |
| PRIV-004 | Privacy & Compliance | No data retention rules | Medium | No | Confirmed | Medium | REL-005, DB-005 | Resolved (#70, #82) |
| PRIV-005 | Privacy & Compliance | Scan photos kept with EXIF metadata and reused for training without consent | Medium | No | Confirmed | Small | SEC-011 | Resolved (#81) |
| QA-002 | Testing | Security behaviour is largely untested | Medium | No | Confirmed | Medium | SEC-* | Open |
| QA-004 | Testing | No load or performance tests | Medium | No | Confirmed | Medium | PERF-005 | Open |
| REL-002 | Reliability | No global error handling or consistent error format for unexpected errors | Medium | No | Confirmed | Small | OBS-001 | Resolved (#67) |
| REL-004 | Reliability | Email delivery has no retry and failures are only logged | Medium | No | Confirmed | Medium | BE-005 | Resolved (#71) |
| REL-005 | Reliability | No background job runner | Medium | No | Confirmed | Medium | None | Resolved (#70) |
| SEC-007 | Security | Access and refresh tokens cannot be revoked; password change keeps old sessions alive | Medium | No | Confirmed | Medium | None | Resolved (#42) |
| SEC-008 | Security | Tokens stored in localStorage with no Content-Security-Policy | Medium | No | Confirmed | Medium | SEC-007, SEC-009 | Open |
| SEC-009 | Security | No security headers (HSTS, CSP, X-Content-Type-Options, frame protection) | Medium | No | Confirmed | Small | AWS-003 | Open |
| SEC-014 | Security | No audit trail for admin and company actions | Medium | No | Confirmed | Medium | OBS-001 | Resolved (#74) |
| AI-005 | AI / ML | Monument recognition confidence is self-reported by the model | Low | No | Confirmed | Medium | AI-004 | Open |
| AI-007 | AI / ML | Vector search is a full scan in Python with JSON vectors | Low | No | Confirmed | Medium | None | Open |
| BE-006 | Backend | Registration race returns 500 instead of 409 | Low | No | Potential risk | Small | None | Open |
| BE-007 | Backend | Uploaded file written before the database commit (orphans) | Low | No | Confirmed | Small | AWS-001 | Open |
| BE-010 | Backend | Refund failure leaves a paid booking for a closed request without alert | Low | No | Confirmed | Small | OBS-002 | Resolved (#52) |
| BL-005 | Business Logic | Server 'today' is UTC while the business runs on Egypt time | Low | No | Potential risk | Small | None | Resolved (#46) |
| BL-006 | Business Logic | Trip totals follow live offer prices, and deleting an offer silently changes trips | Low | No | Confirmed | Medium | None | Resolved (#54) |
| CQ-001 | Code Quality | `environment` setting and other dead configuration | Low | No | Confirmed | Small | SEC-002 | Resolved (#99) |
| CQ-003 | Code Quality | Repeated label maps and formatting logic in the frontend | Low | No | Confirmed | Small | None | Open |
| CQ-004 | Code Quality | Placeholder photos chosen by name heuristics | Low | No | Confirmed | Small | PRIV-006 | Open |
| DB-006 | Database | Default connection pool sizing, no statement timeout for normal queries | Low | No | Confirmed | Small | PERF-005 | Resolved (#62) |
| FE-003 | Frontend | API base URL is hard-wired to the same origin | Low | No | Confirmed | Small | AWS-003 | Open |
| FE-004 | Frontend | Sign-out in one tab is not reflected in other tabs | Low | No | Confirmed | Small | None | Resolved (#42) |
| FE-005 | Frontend | Payment result page polls forever if the provider callback never arrives | Low | No | Confirmed | Small | BE-009 | Open |
| PERF-004 | Performance & Scalability | Frontend ships one 653 kB JavaScript bundle | Low | No | Confirmed | Small | None | Open |
| PRIV-006 | Privacy & Compliance | Licences of bundled photos and AI-generated imagery not documented | Low | No | Could not verify | Small | None | Resolved (#84) |
| QA-003 | Testing | Test isolation: one shared database for the whole session | Low | No | Confirmed | Medium | DB-001 | Open |
| QA-005 | Testing | Coverage gaps in money and model code paths | Low | No | Confirmed | Small | None | Open |
| REL-003 | Reliability | No graceful shutdown/production server configuration | Low | No | Confirmed | Small | DEV-001 | Open (server command and graceful shutdown in #94; rolling-deploy test in Phase 8) |
| SEC-011 | Security | Uploaded file type is trusted from the client header | Low | No | Confirmed | Small | SEC-006 | Resolved (#81) |
| SEC-012 | Security | Account enumeration and timing differences on login/registration | Low | No | Confirmed | Small | SEC-005 | Resolved (#45) |
| SEC-015 | Security | Company sign-up form fields not validated (website, phone) | Low | No | Confirmed | Small | BE-001 | Resolved (#44) |
| SEC-016 | Security | Shared-trip links never expire and expose private notes | Low | No | Confirmed | Small | None | Resolved (#83) |
| SEC-017 | Security | API docs (/docs, /redoc, /openapi.json) are public in production | Low | No | Confirmed | Small | SEC-002 | Resolved (#43) |
| FE-006 | Frontend | No share previews or basic SEO metadata | Improvement | No | Confirmed | Small | None | Open |
| FE-007 | Frontend | Admin delete uses the browser confirm() dialog | Improvement | No | Confirmed | Small | None | Open |
