import pytest

from confkit.dotenv import parse_dotenv


def test_simple_and_quoted_values():
    text = "# app settings\nPORT=8080\n\nNAME='my app'\nGREETING=\"hi there\"\n"
    assert parse_dotenv(text) == {"PORT": "8080", "NAME": "my app", "GREETING": "hi there"}


def test_line_without_equals():
    with pytest.raises(ValueError):
        parse_dotenv("JUSTAKEY")
