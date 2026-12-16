from datetime import date

from datewise.billing import billing_dates


def test_dates_come_from_the_anchor_day():
    assert billing_dates(date(2026, 1, 31), 4) == [
        date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_no_dates():
    assert billing_dates(date(2026, 1, 31), 0) == []
