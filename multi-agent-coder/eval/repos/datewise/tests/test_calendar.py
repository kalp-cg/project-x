from datetime import date

from datewise import days_in_month, is_leap, is_weekend


def test_leap_years():
    assert is_leap(2024)
    assert not is_leap(2023)
    assert not is_leap(1900)
    assert is_leap(2000)


def test_days_in_february():
    assert days_in_month(2000, 2) == 29
    assert days_in_month(2100, 2) == 28


def test_weekend():
    assert is_weekend(date(2026, 12, 19))   # Saturday
    assert not is_weekend(date(2026, 12, 18))  # Friday
