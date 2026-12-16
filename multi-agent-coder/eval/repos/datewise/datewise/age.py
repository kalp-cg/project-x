"""Ages for eligibility checks."""
from datetime import date

from .calendar_utils import is_leap


def _birthday(birth: date, year: int) -> date:
    if birth.month == 2 and birth.day == 29 and not is_leap(year):
        return date(year, 3, 1)
    return birth.replace(year=year)


def age_on(birth: date, on: date) -> int:
    """Age in completed years on the day ``on``."""
    if on < birth:
        raise ValueError("on is before birth")
    years = on.year - birth.year
    if on < _birthday(birth, on.year):
        years -= 1
    return years
