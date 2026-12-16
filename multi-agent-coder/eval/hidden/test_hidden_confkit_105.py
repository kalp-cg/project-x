import pytest

from confkit.validate import ConfigError, validate


def test_every_problem_reported_in_schema_order():
    with pytest.raises(ConfigError) as err:
        validate({"port": "x"}, {"host": str, "port": int, "debug": bool})
    assert err.value.problems == ["missing: host", "port: expected int", "missing: debug"]
