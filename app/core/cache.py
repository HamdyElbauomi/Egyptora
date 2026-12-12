"""A short in-process cache for public answers that rarely change (PERF-001). Owner: Person 1 (shared).

GET /landing, /cities and /interests are the same for everyone and change only when the admin or a company edits
something, yet every visitor's first screen asks for them. Each worker process keeps the answer for
PUBLIC_CACHE_SECONDS (60; 0 = off). Any successful change through /admin or /company routes clears this
process's copy at once (main.py); other workers catch up within the minute. The answers also carry
Cache-Control, so a CDN (CloudFront, AWS-003) can serve them without reaching the API at all.
"""

import threading
import time
from collections.abc import Callable
from typing import TypeVar

from app.core.config import settings

T = TypeVar("T")

_lock = threading.Lock()
_entries: dict[str, tuple[float, object]] = {}


def cached(key: str, build: Callable[[], T]) -> T:
    """build() once per PUBLIC_CACHE_SECONDS per process; concurrent misses may build twice, which is harmless."""
    ttl = settings.public_cache_seconds
    if ttl <= 0:
        return build()
    now = time.monotonic()
    with _lock:
        hit = _entries.get(key)
    if hit is not None and hit[0] > now:
        return hit[1]  # type: ignore[return-value]
    value = build()
    with _lock:
        _entries[key] = (now + ttl, value)
    return value


def clear() -> None:
    with _lock:
        _entries.clear()


def cache_control() -> str:
    ttl = settings.public_cache_seconds
    return f"public, max-age={ttl}" if ttl > 0 else "no-store"
