"""Month arithmetic."""
from datetime import date

from .calendar_utils import days_in_month


def add_months(d: date, n: int) -> date:
    """Add ``n`` months, clamping the day to the end of the target month."""
    index = d.year * 12 + (d.month - 1) + n
    year, month = divmod(index, 12)
    month += 1
    day = min(d.day, days_in_month(year, month))
    return date(year, month, day)
