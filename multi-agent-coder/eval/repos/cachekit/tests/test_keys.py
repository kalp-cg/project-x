import pytest

from cachekit.keys import make_key


def test_parts_are_joined_and_stringified():
    assert make_key("user", 42, "profile").startswith("user:")
    assert make_key("user", 42, "profile").endswith(":42:profile")


def test_namespace_without_colon():
    with pytest.raises(ValueError):
        make_key("a:b", 1)
