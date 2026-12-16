from cachekit.headers import cache_control


def test_zero_max_age_is_no_store():
    assert cache_control(0) == "no-store"
    assert cache_control(0, private=True) == "no-store"
    assert cache_control(-1) == "no-store"
