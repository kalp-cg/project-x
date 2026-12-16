"""Backoff between retries of a failed call."""
import random

BASE_DELAY = 0.5
MAX_DELAY = 30.0


def backoff(attempt: int, rng: random.Random | None = None) -> float:
    """Seconds to wait before retry number ``attempt`` (1-based), with full jitter."""
    if attempt < 1:
        raise ValueError("attempt starts at 1")
    ceiling = min(MAX_DELAY, BASE_DELAY * 2 ** (attempt - 1))
    return (rng or random).uniform(0, ceiling)
