from datetime import date

from datewise.age import age_on


def test_leap_day_birthday_is_first_of_march_in_common_years():
    assert age_on(date(2008, 2, 29), date(2026, 2, 28)) == 17
    assert age_on(date(2008, 2, 29), date(2026, 3, 1)) == 18
