from datetime import date

import pytest

from datewise.age import age_on


def test_age_before_and_on_birthday():
    assert age_on(date(2000, 6, 15), date(2026, 6, 14)) == 25
    assert age_on(date(2000, 6, 15), date(2026, 6, 15)) == 26


def test_leap_day_birthday_in_a_leap_year():
    assert age_on(date(2008, 2, 29), date(2024, 2, 29)) == 16


def test_on_before_birth():
    with pytest.raises(ValueError):
        age_on(date(2020, 1, 1), date(2019, 1, 1))
