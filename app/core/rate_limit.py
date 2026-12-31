"""Rate limits and per-user daily quotas (SEC-005). Owner: Person 1 (shared).

Why: without limits anyone can guess passwords forever, create accounts in bulk, flood companies with booking
requests, or spend the shared model quota (chat, hotel search, scans, place questions, trip planning).

How:
- LIMITS below is the one list of limits (also in the README). Each is "N requests per window" for one key:
  the caller's IP for sign-up/sign-in, the signed-in user for everything else.
- Counters live in PostgreSQL (rate_limit_hits), so every worker and every server shares them; no new service.
  Fixed windows: one UPSERT per limited request. Keys are SHA-256 hashes: no IPs or emails are stored.
- Over the limit: 429 with a Retry-After header and a message saying when to try again.
- Failed sign-ins are also counted per email: after LOGIN_FAILURES_PER_EMAIL wrong passwords in
  LOGIN_LOCK_SECONDS the account can't sign in until the window ends (blocks password guessing from many IPs).
- RATE_LIMITS_ENABLED=false turns it off for tests and local runs; production refuses that (app/core/config.py).
- Behind a load balancer, start uvicorn with --proxy-headers --forwarded-allow-ips=<the balancer's addresses> so
  the client IP is the traveler's, not the balancer's. AWS WAF rate rules (AWS-003) add a first line in front.
"""

import hashlib
import logging
import math
import random
import time
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import BigInteger, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.database import Base, engine
from app.core.deps import get_current_user
from app.modules.accounts.models import User

log = logging.getLogger("egyptora.rate_limit")


class RateLimitHit(Base):
    """One counter per key and window. Old windows are removed now and then by hit()."""

    __tablename__ = "rate_limit_hits"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # sha256 hex of "<limit>:<who>"
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True, index=True)  # unix seconds
    hits: Mapped[int] = mapped_column(Integer, nullable=False)


@dataclass(frozen=True)
class Limit:
    name: str
    requests: int
    seconds: int
    by: str  # "ip" or "user"
    message: str


MINUTE, HOUR, DAY = 60, 3600, 86400

LIMITS: dict[str, Limit] = {
    limit.name: limit
    for limit in [
        # sign-up and sign-in, per IP. One address can be a whole room: people on the same Wi-Fi, or phones behind
        # one mobile carrier address. Password guessing is stopped per account (LOGIN_FAILURES_PER_EMAIL below).
        Limit("login", 100, MINUTE, "ip", "Too many sign-in attempts"),
        Limit("register", 200, HOUR, "ip", "Too many new accounts from this network"),
        Limit("company-register", 5, HOUR, "ip", "Too many company applications from this network"),
        Limit("refresh", 300, MINUTE, "ip", "Too many session refreshes"),
        Limit("email-link", 200, HOUR, "ip", "Too many attempts with email links"),
        Limit("password-forgot", 10, HOUR, "ip", "Too many password reset requests"),
        # signed-in users: features that call the AI, per minute and per day
        Limit("chat", 20, MINUTE, "user", "You're sending messages too fast"),
        Limit("chat-daily", 300, DAY, "user", "You've reached today's chat limit"),
        Limit("hotel-search", 20, MINUTE, "user", "Too many searches"),
        Limit("hotel-search-daily", 300, DAY, "user", "You've reached today's search limit"),
        Limit("scan", 10, MINUTE, "user", "Too many photos at once"),
        Limit("scan-daily", 100, DAY, "user", "You've reached today's photo limit"),
        Limit("place-question", 20, MINUTE, "user", "Too many questions"),
        Limit("place-question-daily", 300, DAY, "user", "You've reached today's question limit"),
        Limit("trip-plan", 10, MINUTE, "user", "Too many trips planned at once"),
        Limit("trip-plan-daily", 100, DAY, "user", "You've reached today's trip planning limit"),
        # signed-in users: writes other people see
        Limit("booking", 10, HOUR, "user", "Too many booking requests"),
        Limit("review", 10, HOUR, "user", "Too many reviews"),
        Limit("password-change", 5, HOUR, "user", "Too many password changes"),
        Limit("data-export", 10, HOUR, "user", "Too many data downloads"),
        Limit("verify-email-resend", 5, HOUR, "user", "Too many confirmation emails"),
        Limit("company-documents", 10, HOUR, "user", "Too many document uploads"),
    ]
}
LOGIN_FAILURES_PER_EMAIL = 10
LOGIN_LOCK_SECONDS = 15 * MINUTE
CLEANUP_CHANCE = 0.01  # about one request in a hundred deletes windows older than a day


def _key(*parts: str) -> str:
    return hashlib.sha256(":".join(parts).encode()).hexdigest()


def _window(seconds: int, now: float) -> int:
    return int(now // seconds * seconds)


def hit(key: str, seconds: int, now: float | None = None) -> int:
    """Adds one request to the key's current window and returns the window's count."""
    now = time.time() if now is None else now
    with engine.begin() as conn:  # its own short transaction: never part of the request's work
        count = conn.execute(
            text(
                "INSERT INTO rate_limit_hits (key, window_start, hits) VALUES (:key, :start, 1) "
                "ON CONFLICT (key, window_start) DO UPDATE SET hits = rate_limit_hits.hits + 1 RETURNING hits"
            ),
            {"key": key, "start": _window(seconds, now)},
        ).scalar_one()
        if random.random() < CLEANUP_CHANCE:  # noqa: S311 - not security sensitive
            conn.execute(text("DELETE FROM rate_limit_hits WHERE window_start < :old"), {"old": int(now) - 2 * DAY})
    return count


def count(key: str, seconds: int, now: float | None = None) -> int:
    now = time.time() if now is None else now
    with engine.connect() as conn:
        value = conn.execute(
            text("SELECT hits FROM rate_limit_hits WHERE key = :key AND window_start = :start"),
            {"key": key, "start": _window(seconds, now)},
        ).scalar()
    return value or 0


def too_many(message: str, seconds: int, now: float | None = None) -> HTTPException:
    now = time.time() if now is None else now
    retry_after = max(1, math.ceil(_window(seconds, now) + seconds - now))
    wait = f"{math.ceil(retry_after / 60)} minute(s)" if retry_after >= 60 else f"{retry_after} seconds"
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"{message}. Please try again in {wait}.",
        headers={"Retry-After": str(retry_after)},
    )


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def check(limit: Limit, who: str) -> None:
    if not settings.rate_limits_enabled:
        return
    if hit(_key(limit.name, who), limit.seconds) > limit.requests:
        log.warning("rate limit %s reached (%d per %ds)", limit.name, limit.requests, limit.seconds)
        raise too_many(limit.message, limit.seconds)


def by_ip(*names: str):
    """Dependency for routes without a signed-in user: Depends(by_ip("login"))."""

    def dependency(request: Request) -> None:
        for name in names:
            check(LIMITS[name], client_ip(request))

    return dependency


def by_user(*names: str):
    """Dependency for signed-in routes: Depends(by_user("chat", "chat-daily")). Checks the login first."""

    def dependency(user: User = Depends(get_current_user)) -> None:
        for name in names:
            check(LIMITS[name], f"user:{user.id}")

    return dependency


# ---------- failed sign-ins per email ----------


def _login_key(email: str) -> str:
    return _key("login-failures", email.strip().lower())


def check_login_lock(email: str) -> None:
    """Before checking the password: refuse while the email has too many recent failures."""
    if settings.rate_limits_enabled and count(_login_key(email), LOGIN_LOCK_SECONDS) >= LOGIN_FAILURES_PER_EMAIL:
        log.warning("sign-in locked for an email after %d failures", LOGIN_FAILURES_PER_EMAIL)
        raise too_many("Too many wrong passwords for this account", LOGIN_LOCK_SECONDS)


def record_login_failure(email: str) -> None:
    if settings.rate_limits_enabled:
        hit(_login_key(email), LOGIN_LOCK_SECONDS)


def clear_login_failures(email: str) -> None:
    """After a password reset the account owner is back in: forget the wrong passwords counted so far."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM rate_limit_hits WHERE key = :key"), {"key": _login_key(email)})


RESET_EMAILS_PER_ADDRESS = 3  # per hour; more requests get the same answer but no email


def reset_email_allowed(email: str) -> bool:
    """Silently caps reset emails to one address, so nobody can flood an inbox. Always true when limits are off."""
    if not settings.rate_limits_enabled:
        return True
    return hit(_key("password-forgot-email", email.strip().lower()), HOUR) <= RESET_EMAILS_PER_ADDRESS
