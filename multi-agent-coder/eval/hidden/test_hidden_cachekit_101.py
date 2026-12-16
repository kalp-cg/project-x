from cachekit import keys
from cachekit.keys import make_key


def test_keys_carry_the_version():
    assert make_key("user", 42) == "user:v1:42"
    assert make_key("user", 42, "profile") == "user:v1:42:profile"
    assert keys.KEY_VERSION == 1
