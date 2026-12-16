"""Case conversion helpers."""
import re

from .constants import SMALL_WORDS

_ACRONYM_BOUNDARY = re.compile(r"([A-Z]+)([A-Z][a-z])")
_WORD_BOUNDARY = re.compile(r"([a-z0-9])([A-Z])")


def camel_to_snake(name: str) -> str:
    """Convert CamelCase or camelCase to snake_case.

    Runs of capitals are treated as one word: ``HTTPServerError`` becomes
    ``http_server_error``.
    """
    name = _ACRONYM_BOUNDARY.sub(r"\1_\2", name)
    name = _WORD_BOUNDARY.sub(r"\1_\2", name)
    return name.lower()


def snake_to_camel(name: str, upper_first: bool = False) -> str:
    """Convert snake_case to camelCase (or PascalCase with ``upper_first``)."""
    parts = [p for p in name.split("_") if p]
    if not parts:
        return ""
    head = parts[0].capitalize() if upper_first else parts[0].lower()
    return head + "".join(p.capitalize() for p in parts[1:])


def title_case(text: str) -> str:
    """Title-case a headline.

    Small words (see ``SMALL_WORDS``) stay lowercase, except the first and
    last word, which are always capitalized.
    """
    words = text.split()
    out = []
    last = len(words) - 1
    for i, word in enumerate(words):
        lower = word.lower()
        if 0 < i < last and lower in SMALL_WORDS:
            out.append(lower)
        else:
            out.append(lower[:1].upper() + lower[1:])
    return " ".join(out)
