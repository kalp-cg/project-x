"""Counted nouns for UI text."""
from .constants import IRREGULAR_PLURALS


def pluralize(count: int, word: str) -> str:
    """'1 item', '2 items'."""
    if count == 1:
        return f"{count} {word}"
    plural = IRREGULAR_PLURALS.get(word)
    if plural is None:
        plural = word + ("es" if word.endswith(("s", "x", "ch", "sh")) else "s")
    return f"{count} {plural}"
