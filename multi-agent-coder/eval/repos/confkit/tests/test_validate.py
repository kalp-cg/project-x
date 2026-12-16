import pytest

from confkit.validate import ConfigError, validate

SCHEMA = {"host": str, "port": int, "debug": bool}


def test_valid_config():
    validate({"host": "db", "port": 5432, "debug": False}, SCHEMA)


def test_bool_is_not_an_int():
    with pytest.raises(ConfigError):
        validate({"host": "db", "port": True, "debug": False}, SCHEMA)
