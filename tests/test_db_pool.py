"""DB-006: the connection pool comes from settings, and long queries are cancelled."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.core.database import engine, engine_options


def test_pool_follows_the_settings():
    pool = engine.pool
    assert pool.size() == settings.db_pool_size and pool._max_overflow == settings.db_max_overflow  # noqa: SLF001
    assert pool._timeout == settings.db_pool_timeout_seconds and pool._recycle == 1800  # noqa: SLF001


def test_every_api_connection_has_a_statement_timeout():
    with engine.connect() as conn:
        assert conn.execute(text("SHOW statement_timeout")).scalar() == f"{settings.db_statement_timeout_ms // 1000}s"


def test_a_query_past_the_timeout_is_cancelled():
    short = create_engine(settings.database_url, **engine_options(200, 1, 0))
    try:
        with short.connect() as conn, pytest.raises(OperationalError, match="statement timeout"):
            conn.execute(text("SELECT pg_sleep(2)"))
    finally:
        short.dispose()


def test_zero_means_no_timeout():
    assert "connect_args" not in engine_options(0, 1, 0)
