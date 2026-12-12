"""Database engine, session and the shared declarative Base.

Owner: Person 1 (shared — ask before changing).
"""

from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import settings


def engine_options(statement_timeout_ms: int, pool_size: int, max_overflow: int) -> dict:
    """DB-006: pool sized from settings, connections checked before use and renewed every 30 minutes (the
    database or a proxy may close idle ones), and a statement timeout set on every connection."""
    options: dict = {
        "pool_pre_ping": True,
        "pool_size": pool_size,
        "max_overflow": max_overflow,
        "pool_timeout": settings.db_pool_timeout_seconds,
        "pool_recycle": 1800,
    }
    if statement_timeout_ms > 0:
        options["connect_args"] = {"options": f"-c statement_timeout={statement_timeout_ms}"}
    return options


engine = create_engine(
    settings.database_url,
    **engine_options(settings.db_statement_timeout_ms, settings.db_pool_size, settings.db_max_overflow),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class IdMixin:
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def release_connection(db: Session) -> None:
    """Call before a slow outside call (the language model) when nothing is waiting to be saved: ends the
    read-only transaction so the connection goes back to the pool while the request waits (PERF-002). Objects
    already loaded stay usable (expire_on_commit=False); the next query takes a connection again."""
    if db.new or db.dirty or db.deleted:
        raise RuntimeError("release_connection() would commit unsaved changes")
    db.commit()
