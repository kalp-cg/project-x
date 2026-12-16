from datetime import timedelta

import pytest

from datewise import format_duration, parse_duration


def test_parse_simple():
    assert parse_duration("1h30m") == timedelta(hours=1, minutes=30)
    assert parse_duration("2d") == timedelta(days=2)


def test_parse_rejects_garbage():
    for bad in ["1h30", "abc", "1x", "h1", ""]:
        with pytest.raises(ValueError):
            parse_duration(bad)


def test_roundtrip():
    td = timedelta(days=1, minutes=5, seconds=3)
    assert parse_duration(format_duration(td)) == td
