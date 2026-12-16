from cachekit import TokenBucket


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_burst_then_block():
    clock = FakeClock()
    b = TokenBucket(rate=1, capacity=3, clock=clock)
    assert [b.allow() for _ in range(4)] == [True, True, True, False]


def test_refill_never_exceeds_capacity():
    clock = FakeClock()
    b = TokenBucket(rate=1, capacity=3, clock=clock)
    clock.now += 1000
    assert b.tokens == 3
    assert [b.allow() for _ in range(4)] == [True, True, True, False]
