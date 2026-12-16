"""Fiscal periods."""
from datetime import date

FY_START_MONTH = 4  # April


def fiscal_quarter(d: date) -> tuple[int, int]:
    """(fiscal year, quarter) of a date."""
    if d.month >= FY_START_MONTH:
        year = d.year
    else:
        year = d.year - 1
    quarter = (d.month - FY_START_MONTH) % 12 // 3 + 1
    return year, quarter
