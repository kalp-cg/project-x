"""Whitespace clean-up for user-entered text."""
import re

_SPACES = re.compile(r"[^\S\u00a0]+")


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace into one space and trim both ends."""
    return _SPACES.sub(" ", text).strip(" ")
