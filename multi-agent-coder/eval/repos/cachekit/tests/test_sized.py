from cachekit.sized import SizedCache


def test_evicts_least_recently_used_by_size():
    c = SizedCache(10)
    assert c.put("a", b"12345") and c.put("b", b"1234")
    c.get("a")
    c.put("c", b"123")
    assert c.get("b") is None and c.get("a") == b"12345" and c.used == 8
