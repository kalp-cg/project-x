from datetime import date

from datewise import add_business_days, business_days_between

FRI = date(2026, 12, 18)
MON = date(2026, 12, 21)


def test_add_skips_weekend():
    assert add_business_days(FRI, 1) == MON


def test_add_skips_holidays():
    assert add_business_days(FRI, 1, holidays=[MON]) == date(2026, 12, 22)


def test_add_backwards():
    assert add_business_days(MON, -1) == FRI


def test_between_friday_and_monday():
    assert business_days_between(FRI, MON) == 1
    assert business_days_between(FRI, date(2026, 12, 20)) == 0
