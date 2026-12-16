from datetime import date

from datewise.weeks import week_label


def test_iso_weeks():
    assert week_label(date(2027, 1, 1)) == "2026-W53"
    assert week_label(date(2026, 12, 14)) == week_label(date(2026, 12, 20)) == "2026-W51"
