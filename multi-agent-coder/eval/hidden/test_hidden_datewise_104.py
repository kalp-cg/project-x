from datetime import date

from datewise.formatting import format_date


def test_day_without_leading_zero():
    assert format_date(date(2026, 12, 5)) == "5 Dec 2026"
