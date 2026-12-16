import pytest

from cachekit.retry import backoff


class Highest:
    def uniform(self, low, high):
        return high


def test_first_retries_double():
    assert [backoff(n, Highest()) for n in (1, 2, 3)] == [0.5, 1.0, 2.0]


def test_attempt_starts_at_one():
    with pytest.raises(ValueError):
        backoff(0)
