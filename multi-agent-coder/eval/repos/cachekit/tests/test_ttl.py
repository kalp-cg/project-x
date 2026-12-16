from cachekit import TTLCache


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_value_before_expiry():
    clock = FakeClock()
    c = TTLCache(10, clock)
    c.set("k", "v")
    clock.now += 9.9
    assert c.get("k") == "v"


def test_expires_exactly_at_ttl():
    clock = FakeClock()
    c = TTLCache(10, clock)
    c.set("k", "v")
    clock.now += 10
    assert c.get("k") is None
    assert len(c) == 0
