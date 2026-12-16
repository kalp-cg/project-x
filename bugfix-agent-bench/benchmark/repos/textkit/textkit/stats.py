"""Reading statistics."""
import math
import re

_WORD = re.compile(r"\b[\w']+\b")


def word_count(text: str) -> int:
    """Count words; apostrophes stay inside a word (``don't`` is one word)."""
    return len(_WORD.findall(text))


def reading_time(text: str, words_per_minute: int = 200) -> int:
    """Estimated minutes to read ``text``, rounded up. Empty text is 0."""
    if words_per_minute <= 0:
        raise ValueError("words_per_minute must be positive")
    words = word_count(text)
    return math.ceil(words / words_per_minute)
