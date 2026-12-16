from cachekit import memoize


def test_memoizes():
    calls = []

    @memoize(maxsize=8)
    def square(x):
        calls.append(x)
        return x * x

    assert square(3) == 9
    assert square(3) == 9
    assert calls == [3]
    assert square.cache_info().hits == 1


def test_kwarg_order_shares_cache_entry():
    @memoize()
    def add(a=0, b=0):
        return a + b

    add(a=1, b=2)
    add(b=2, a=1)
    info = add.cache_info()
    assert (info.hits, info.misses) == (1, 1)


def test_cache_clear_resets_info():
    @memoize()
    def ident(x):
        return x

    ident(1)
    ident(1)
    ident.cache_clear()
    assert ident.cache_info() == (0, 0, 0)
