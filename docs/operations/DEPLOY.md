# Releasing and rolling back (DEV-003)

How a new version reaches a server, and how to undo it. The commands work the same in Docker Compose (on a laptop)
and on AWS (Phase 8: the same image, run as one-off ECS tasks and services).

## The order of a release

1. **CI is green** on the commit (tests, frontend, images).
2. **Build the images** for that commit and tag them with it (`egyptora-api:<git sha>`, `egyptora-web:<git sha>`).
   Never deploy `latest`: a tag must always mean the same image.
3. **Run the migrations once**, with the new image, before the new API starts:

   ```bash
   docker compose --profile app run --rm migrate          # laptop
   # AWS: a one-off ECS task with the new image and command ["alembic", "upgrade", "head"]
   ```

   It exits 0 when done. If it fails, stop: the old version is still running on the old schema.
4. **Roll out the API and the worker** with the new image. Each old process gets SIGTERM and finishes its requests
   or job first (REL-003); the load balancer only sends traffic to a new task once `/health/ready` says the
   database is up and at the migration head (REL-001).
5. **Check:** `/health/ready` is 200, the admin overview shows no failed or late jobs, Sentry shows no new errors.

Because step 3 runs before step 4, for a short time the **old code runs on the new schema**. So every migration
must be safe for the version before it ("expand, then contract"):

- **Expand** (safe in one release): add a table, a nullable column or one with a default, an index, an enum value.
- **Contract** (needs two releases): to remove or rename a column or table, first release code that no longer uses
  it, then drop it in a later release. Never rename in place.
- A migration that rewrites a big table runs while the site is up: keep it small, or do it in batches.

## Rolling back

**The code (usual case).** Deploy the previous image tag again (step 4 only). With expand-only migrations the old
code works on the new schema, so nothing else is needed.

**The schema (rare).** Only when a migration itself is wrong. Every migration has a `downgrade()`, and CI applies,
undoes and re-applies each one (`tests/test_migrations.py`), so one step back works:

```bash
alembic current                  # where the database is, e.g. 0027
alembic downgrade -1             # one migration back (or: alembic downgrade 0026)
```

Then deploy the image that matches that revision. A downgrade that drops a column drops its data: **take an RDS
snapshot before any downgrade on a server** (DB-005), and prefer fixing forward with a new migration.

## Who may do it

On AWS the pipeline does steps 2–4 for staging on every merge to main (DEV-002, Phase 8). Production is the same
steps with a manual approval. Run a downgrade on a server only by hand, after the snapshot.
