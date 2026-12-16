"""Business-day arithmetic. A business day is a weekday that is not a holiday."""
from collections.abc import Iterable
from datetime import date, timedelta

from .calendar_utils import is_weekend


def _is_business_day(d: date, holidays: frozenset[date]) -> bool:
    return not is_weekend(d) and d not in holidays


def add_business_days(start: date, n: int, holidays: Iterable[date] = ()) -> date:
    """Move ``n`` business days from ``start`` (backwards when ``n`` < 0)."""
    hol = frozenset(holidays)
    step = 1 if n >= 0 else -1
    d = start
    remaining = abs(n)
    while remaining:
        d += timedelta(days=step)
        if _is_business_day(d, hol):
            remaining -= 1
    return d


def business_days_between(start: date, end: date, holidays: Iterable[date] = ()) -> int:
    """Business days after ``start`` up to and including ``end``."""
    if end < start:
        return -business_days_between(end, start, holidays)
    hol = frozenset(holidays)
    count = 0
    d = start + timedelta(days=1)
    while d <= end:
        if _is_business_day(d, hol):
            count += 1
        d += timedelta(days=1)
    return count
