from datetime import date

from datewise.billing import billing_dates


def test_mid_month_anchor():
    assert billing_dates(date(2026, 1, 15), 3) == [date(2026, 1, 15), date(2026, 2, 15), date(2026, 3, 15)]
