"""The business clock: Egypt time (BL-005). Owner: Person 1 (shared).

Servers run in UTC, but hotels, check-in days and "today" are Egyptian. Between midnight and 02:00 Cairo time
(03:00 in summer) a UTC server still thinks it is yesterday, so every business date comes from here:
`clock.today()`, never `date.today()`. Timestamps stored in the database stay timezone-aware (UTC is fine there).
Tests move the clock by replacing `clock.now`.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Africa/Cairo")


def now() -> datetime:
    return datetime.now(BUSINESS_TZ)


def today() -> date:
    """Today's date in Cairo."""
    return now().date()
