from datetime import date

from datewise.fiscal import fiscal_quarter


def test_fiscal_year_named_after_its_start():
    assert fiscal_quarter(date(2026, 5, 15)) == (2026, 1)
    assert fiscal_quarter(date(2027, 3, 15)) == (2026, 4)
    assert fiscal_quarter(date(2026, 4, 1)) == (2026, 1)
    assert fiscal_quarter(date(2026, 3, 31)) == (2025, 4)
