"""Health checks for the load balancer (REL-001). Owner: Person 1 (shared).

/health        liveness: the process answers. Nothing else, so a database outage never makes the platform restart
               every instance in a loop.
/health/ready  readiness: the database answers and its schema is at the code's migration head. 503 otherwise, so
               the load balancer stops sending traffic here (a new release whose migrations haven't run yet stays
               out too).

Neither says anything about the setup (versions, AI mode, hosts): they are public.
"""

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from app.core.config import settings

ROOT = Path(__file__).resolve().parents[2]
router = APIRouter(tags=["Health"])


@lru_cache
def code_heads() -> frozenset[str]:
    """The migration head(s) this code expects, read once from the migrations folder."""
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("path_separator", "os")
    return frozenset(ScriptDirectory.from_config(config).get_heads())


@lru_cache
def probe_engine() -> Engine:
    """Its own engine, a fresh connection per probe (NullPool), with short timeouts: a probe proves the database is
    reachable now, never waits behind busy requests for a pooled connection, and never hangs the worker."""
    return create_engine(
        settings.database_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=2000"},
    )


def check() -> dict[str, str]:
    try:
        with probe_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
            try:
                versions = {row[0] for row in conn.execute(text("SELECT version_num FROM alembic_version"))}
            except Exception:
                versions = set()
    except Exception:
        return {"database": "down", "migrations": "unknown"}
    return {"database": "ok", "migrations": "ok" if versions == code_heads() else "not at head"}


@router.get("/health")
def health() -> dict:
    """Liveness: the process is up."""
    return {"status": "ok"}


@router.get("/health/ready", responses={503: {"description": "Not ready: database down or migrations not at head"}})
def ready() -> JSONResponse:
    """Readiness: the database answers and the schema matches this code. 503 tells the load balancer to wait."""
    checks = check()
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse({"status": "ready" if ok else "not ready", "checks": checks}, status_code=200 if ok else 503)
