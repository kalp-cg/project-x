from cachekit.retry import backoff


class Highest:
    def uniform(self, low, high):
        return high


def test_ceiling_is_thirty_seconds():
    assert backoff(6, Highest()) == 16.0
    assert backoff(7, Highest()) == 30.0
    assert backoff(20, Highest()) == 30.0
