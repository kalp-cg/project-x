import pytest

from textkit import truncate


def test_short_text_unchanged():
    assert truncate("hello", 10) == "hello"


def test_truncate_respects_limit():
    out = truncate("The quick brown fox jumps", 10)
    assert len(out) <= 10
    assert out.endswith("…")


def test_custom_suffix():
    assert truncate("abcdefghij", 6, suffix="...") == "abc..."


def test_limit_smaller_than_suffix():
    with pytest.raises(ValueError):
        truncate("abc", 1, suffix="...")
