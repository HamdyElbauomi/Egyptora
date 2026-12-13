"""Model usage per day and the daily limit (AI-001). Owner: Person 5.

Every model call is counted in ai_usage (one row per Cairo day, feature and model): calls that answered, calls
that failed, calls skipped without reaching the provider (paused by the breaker, busy, or over the limit) and the
tokens the provider reported. The admin sees it in AI quality, and the overview warns when today's calls near
the limit.

OBS-003: the row also adds up how long answered calls took (average latency per feature), and LLM_PRICES turns
tokens into an estimated cost in US dollars for the models it lists (provider prices per million tokens).

LLM_DAILY_LIMIT caps the calls that reach the provider per day across the whole site (0 = no cap). Past it,
every feature answers with its rules until midnight Cairo time, so a traffic spike or a loop can't run up the
bill or exhaust a free tier. Per-user daily quotas (SEC-005) still come first.
"""

import logging
from datetime import date

from sqlalchemy import BigInteger, Date, Integer, String, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, mapped_column

from app.core import clock
from app.core.config import settings
from app.core.database import Base, SessionLocal
from app.core.events import event

log = logging.getLogger("egyptora.llm")


class AIUsage(Base):
    __tablename__ = "ai_usage"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    feature: Mapped[str] = mapped_column(String(30), primary_key=True)  # chat | search | qa | scan | embeddings
    model: Mapped[str] = mapped_column(String(120), primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # answered by the provider
    failures: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # reached it, then failed
    skipped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # breaker, busy or over the limit
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    answer_ms: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")  # summed over answered calls


def cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    """Estimated cost from LLM_PRICES ({"model": [input, output] USD per million tokens}); None if not priced."""
    price = settings.llm_prices.get(model)
    if price is None:
        return None
    return round((prompt_tokens * price[0] + completion_tokens * price[1]) / 1_000_000, 4)


def calls_today() -> int:
    """Calls that reached the provider today (answered or failed), across all features."""
    with SessionLocal() as db:
        return int(
            db.scalar(
                select(func.coalesce(func.sum(AIUsage.calls + AIUsage.failures), 0)).where(AIUsage.day == clock.today())
            )
            or 0
        )


def over_daily_limit() -> bool:
    return settings.llm_daily_limit > 0 and calls_today() >= settings.llm_daily_limit


def record(
    feature: str, model: str, outcome: str, prompt_tokens: int = 0, completion_tokens: int = 0, ms: int = 0
) -> None:
    """outcome: "ok" | "failed" | "skipped"; ms: how long an answered call took. Never raises: counting must not
    break an answer."""
    column = {"ok": "calls", "failed": "failures", "skipped": "skipped"}[outcome]
    if outcome != "ok":  # OBS-002: the AI answered with its rules instead of the model
        event("ai.fallback", feature=feature, reason=outcome)
    values = {
        "day": clock.today(),
        "feature": feature[:30],
        "model": (model or "?")[:120],
        column: 1,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "answer_ms": ms,
    }
    table = AIUsage.__table__
    stmt = insert(table).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["day", "feature", "model"],
        set_={
            column: getattr(table.c, column) + 1,
            "prompt_tokens": table.c.prompt_tokens + prompt_tokens,
            "completion_tokens": table.c.completion_tokens + completion_tokens,
            "answer_ms": table.c.answer_ms + ms,
        },
    )
    try:
        with SessionLocal() as db:
            db.execute(stmt)
            db.commit()
    except Exception as exc:  # noqa: BLE001 - usage counting is best effort
        log.warning("could not record model usage: %s", exc.__class__.__name__)
