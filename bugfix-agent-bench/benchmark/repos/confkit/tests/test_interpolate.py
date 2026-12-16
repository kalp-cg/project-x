import pytest

from confkit import interpolate
from confkit.interpolate import MissingVariable


def test_simple():
    assert interpolate("${HOME}/app", {"HOME": "/h"}) == "/h/app"


def test_default_when_unset_or_empty():
    assert interpolate("${PORT:-8080}", {}) == "8080"
    assert interpolate("${PORT:-8080}", {"PORT": ""}) == "8080"
    assert interpolate("${PORT:-8080}", {"PORT": "9000"}) == "9000"


def test_dollar_escape():
    assert interpolate("cost: $$5", {}) == "cost: $5"


def test_missing_raises():
    with pytest.raises(MissingVariable):
        interpolate("${NOPE}", {})
