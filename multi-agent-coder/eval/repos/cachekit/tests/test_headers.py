from cachekit.headers import cache_control


def test_public_and_private():
    assert cache_control(300) == "public, max-age=300, stale-while-revalidate=60"
    assert cache_control(60, private=True) == "private, max-age=60"
