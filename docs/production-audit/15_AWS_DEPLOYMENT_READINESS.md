# 15 — AWS Deployment Readiness Audit

> Egyptora production readiness audit · baseline 2026-11-29 at a3ab873 (main) · updated 2026-12-15 after Phase 7 at main 999da73 · these documents change no application code.

Scope: what must exist before the app can run on AWS. No AWS resource was created or contacted during this audit. Items marked "Infrastructure task" are missing pieces, not defects in existing code.

## Summary

| Critical | High | Medium | Low | Improvement | Total | Release blockers | Resolved | Open blockers |
|---|---|---|---|---|---|---|---|---|
| 0 | 4 | 4 | 0 | 0 | 8 | 8 | 0 | 8 |

**Category score after Phase 7: 20 / 100** (baseline 12). The app reads configuration from environment variables, checked per environment (DEV-004), and uses PostgreSQL 16, both portable to AWS. CI publishes API and web images to GHCR (DEV-001, DEV-002), and the staging/prod variables are listed with their source. Nothing exists in AWS yet: no IaC, no S3 storage, no secrets management, no monitoring (AWS-001..AWS-008).

| Issue ID | Title | Severity | Blocker | Confidence | Effort | Status |
|---|---|---|---|---|---|---|
| AWS-001 | Uploads stored on the local filesystem (not stateless) | High | Yes | Confirmed | Medium | Open |
| AWS-002 | Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned | High | Yes | Confirmed | Medium | Open |
| AWS-003 | Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF | High | Yes | Confirmed | Medium | Open |
| AWS-004 | Compute: container service, autoscaling and health checks | Medium | Yes | Confirmed | Medium | Open |
| AWS-005 | Secrets management | High | Yes | Confirmed | Small | Open |
| AWS-006 | Email sending service (SES) and domain authentication | Medium | Yes | Confirmed | Small | Open |
| AWS-007 | No Infrastructure as Code, IAM least-privilege or cost plan | Medium | Yes | Confirmed | Large | Open |
| AWS-008 | Monitoring and logs in AWS | Medium | Yes | Confirmed | Small | Open |

## Findings

### AWS-001 — Uploads stored on the local filesystem (not stateless)

| Field | Value |
|---|---|
| Issue ID | AWS-001 |
| Category | AWS Deployment Readiness |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | SEC-006 |
| Remediation phase | 8 |

- **Location:** app/core/storage.py:17-45 (`settings.upload_dir`), app/main.py:94
- **Current behavior:** Files are written to the container disk. With more than one instance, or after a redeploy, files disappear or exist on only one instance.
- **Expected behavior:** S3 (private + public buckets), served via CloudFront/presigned URLs.
- **Evidence:** storage.py writes with Path.write_bytes.
- **Reproduction steps:** N/A
- **Root cause:** Local development design (the module notes S3 as a later swap).
- **Impact:** Lost licenses/photos; broken images; blocks horizontal scaling.
- **Recommended fix:** Implement an S3 backend behind the same functions; migrate existing files.
- **Acceptance criteria:** Two instances serve the same files; redeploy keeps them.
- **Verification method:** Staging test with 2 tasks.

### AWS-002 — Database: managed PostgreSQL, backups, encryption and network isolation to be provisioned

| Field | Value |
|---|---|
| Issue ID | AWS-002 |
| Category | AWS Deployment Readiness |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | AWS-007 |
| Remediation phase | 8 |

- **Location:** docker-compose.yml (dev only)
- **Current behavior:** Infrastructure task: no RDS definition, backup, Multi-AZ, encryption or private subnet plan exists yet.
- **Expected behavior:** RDS PostgreSQL 16 in private subnets, encryption at rest, automated backups + PITR, Multi-AZ for prod, separate read-only role (SEC-004).
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not provisioned yet.
- **Impact:** N/A until deployment.
- **Recommended fix:** Provision with IaC (AWS-007).
- **Acceptance criteria:** RDS reachable only from the API security group; restore drill done (DB-005).
- **Verification method:** Staging checks.

### AWS-003 — Edge: HTTPS, CloudFront routing for SPA + /api + /uploads, WAF

| Field | Value |
|---|---|
| Issue ID | AWS-003 |
| Category | AWS Deployment Readiness |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | AWS-007 |
| Remediation phase | 8 |

- **Location:** frontend/src/api/client.ts:7; app/main.py:46-52 (CORS from settings)
- **Current behavior:** Infrastructure task: TLS certificates, CloudFront behaviours (SPA, /api/*, /uploads/*), SPA fallback to index.html, WAF and security headers are not defined.
- **Expected behavior:** ACM certificate, CloudFront with behaviours, response headers policy (SEC-009), WAF with rate rules (SEC-005).
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not provisioned.
- **Impact:** No HTTPS or edge protection until done.
- **Recommended fix:** Define in IaC.
- **Acceptance criteria:** HTTPS only; SPA deep links work; /api routed to ALB.
- **Verification method:** Staging smoke tests.

### AWS-004 — Compute: container service, autoscaling and health checks

| Field | Value |
|---|---|
| Issue ID | AWS-004 |
| Category | AWS Deployment Readiness |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Medium |
| Dependencies | DEV-001, REL-001 |
| Remediation phase | 8 |

- **Location:** Repository (no task definitions)
- **Current behavior:** Infrastructure task: ECS Fargate (or App Runner) service, ALB health checks on /health/ready (REL-001), autoscaling and a worker service (REL-005).
- **Expected behavior:** Defined services with min 2 tasks in prod across AZs.
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not provisioned.
- **Impact:** N/A
- **Recommended fix:** IaC for ECS + ALB + autoscaling.
- **Acceptance criteria:** Rolling deploy with zero failed health checks.
- **Verification method:** Staging deploy.

#### Phase 5 progress (2026-12-13, main 617befa) — still open

- **What exists now:** /health (liveness) and /health/ready (database + migration head, 503 otherwise) for the load balancer (REL-001, #68); the job worker to run as a second service (`python -m scripts.worker`, REL-005, #70).
- **Why still open:** the AWS service itself is Phase 8.


### AWS-005 — Secrets management

| Field | Value |
|---|---|
| Issue ID | AWS-005 |
| Category | AWS Deployment Readiness |
| Severity | High |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | SEC-002 |
| Remediation phase | 8 |

- **Location:** app/core/config.py (reads env/.env); local .env holds the OpenRouter key
- **Current behavior:** Infrastructure task: JWT secret, DB credentials, Paymob keys, SMTP credentials and the model API key must come from Secrets Manager/SSM, injected into tasks; the model key used during development should be rotated.
- **Expected behavior:** No secrets in images, repo or plain task definitions; rotation documented.
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not provisioned.
- **Impact:** Leaked keys
- **Recommended fix:** Secrets Manager + ECS secrets; rotate development keys before launch.
- **Acceptance criteria:** Secrets only in Secrets Manager; least-privilege access.
- **Verification method:** Review of task definitions.

### AWS-006 — Email sending service (SES) and domain authentication

| Field | Value |
|---|---|
| Issue ID | AWS-006 |
| Category | AWS Deployment Readiness |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | REL-004 |
| Remediation phase | 8 |

- **Location:** app/core/mailer.py (SMTP settings)
- **Current behavior:** Infrastructure task: SES (or another provider) with verified domain, SPF/DKIM/DMARC, production access and bounce handling.
- **Expected behavior:** Deliverable transactional email.
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not provisioned.
- **Impact:** Emails land in spam or are not sent.
- **Recommended fix:** Configure SES; consider the SES API via a worker (REL-004).
- **Acceptance criteria:** Test emails pass SPF/DKIM.
- **Verification method:** Staging test.

### AWS-007 — No Infrastructure as Code, IAM least-privilege or cost plan

| Field | Value |
|---|---|
| Issue ID | AWS-007 |
| Category | AWS Deployment Readiness |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Large |
| Dependencies | None |
| Remediation phase | 8 |

- **Location:** Repository (no Terraform/CDK/CloudFormation)
- **Current behavior:** Infrastructure task: networks, RDS, S3, ECS, CloudFront, WAF, alarms, IAM roles and budgets are not described as code.
- **Expected behavior:** IaC for every resource, per-environment stacks, least-privilege task roles, AWS Budgets alarms.
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not started.
- **Impact:** Unrepeatable, drift-prone infrastructure.
- **Recommended fix:** Choose CDK or Terraform; start with staging.
- **Acceptance criteria:** Staging fully created from code.
- **Verification method:** Plan/apply in CI.

### AWS-008 — Monitoring and logs in AWS

| Field | Value |
|---|---|
| Issue ID | AWS-008 |
| Category | AWS Deployment Readiness |
| Severity | Medium |
| Release blocker | Yes |
| Status | Open |
| Confidence | Confirmed |
| Effort | Small |
| Dependencies | OBS-001, OBS-002 |
| Remediation phase | 8 |

- **Location:** See OBS-001, OBS-002
- **Current behavior:** Infrastructure task: CloudWatch log groups with retention, dashboards, alarms (5xx, latency, CPU, DB connections, payment failures), on-call notification.
- **Expected behavior:** Alarms routed to the team.
- **Evidence:** N/A
- **Reproduction steps:** N/A
- **Root cause:** Not provisioned.
- **Impact:** Blind operations.
- **Recommended fix:** Create with IaC.
- **Acceptance criteria:** Alarm test in staging.
- **Verification method:** Staging drill.

#### Phase 5 progress (2026-12-13, main 617befa) — still open

- **What exists now:** JSON logs with request ids on stdout (OBS-001), business events as log lines and Sentry behind SENTRY_DSN (OBS-002); docs/operations/MONITORING.md lists the metric filters and alarms to create.
- **Why still open:** CloudWatch log groups, retention, metric filters, alarms and SNS are Phase 8.

