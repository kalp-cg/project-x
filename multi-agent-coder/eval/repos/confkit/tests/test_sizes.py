import pytest

from confkit.sizes import parse_size


def test_plain_bytes():
    assert parse_size("512") == 512
    assert parse_size("64 b") == 64


def test_invalid_sizes():
    for bad in ("", "MB", "10 parsecs", "-5MB"):
        with pytest.raises(ValueError):
            parse_size(bad)
