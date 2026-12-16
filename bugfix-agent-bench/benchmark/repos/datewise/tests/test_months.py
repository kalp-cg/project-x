from datetime import date

from datewise import add_months


def test_simple():
    assert add_months(date(2026, 1, 15), 1) == date(2026, 2, 15)


def test_clamps_to_month_end():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)


def test_across_years_and_backwards():
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert add_months(date(2026, 3, 31), -1) == date(2026, 2, 28)
