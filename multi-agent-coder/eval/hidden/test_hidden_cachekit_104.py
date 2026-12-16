from cachekit.sized import SizedCache


def test_oversized_value_is_not_stored_and_evicts_nothing():
    c = SizedCache(10)
    c.put("a", b"1234")
    c.put("b", b"5678")
    assert c.put("big", b"x" * 11) is False
    assert len(c) == 2 and c.used == 8
    assert c.get("a") == b"1234" and c.get("big") is None
