import re
from datetime import date

from datewise.weeks import week_label


def test_label_format():
    assert re.fullmatch(r"\d{4}-W\d{2}", week_label(date(2026, 6, 10)))
