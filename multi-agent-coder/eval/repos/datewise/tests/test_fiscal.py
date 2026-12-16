from datetime import date

from datewise.fiscal import fiscal_quarter


def test_quarters_start_in_april():
    assert [fiscal_quarter(date(2026, m, 1))[1] for m in (4, 7, 10, 1)] == [1, 2, 3, 4]
