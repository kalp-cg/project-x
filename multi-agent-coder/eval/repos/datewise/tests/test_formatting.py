from datetime import date

from datewise.formatting import format_date


def test_two_digit_day():
    assert format_date(date(2026, 12, 16)) == "16 Dec 2026"
