"""Previews of longer text."""
import re

_SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def excerpt(text: str, limit: int) -> str:
    """A preview of ``text`` of at most ``limit`` characters."""
    if limit < 2:
        raise ValueError("limit must be at least 2")
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    ends = [m.end() for m in _SENTENCE_END.finditer(text) if m.end() <= limit]
    if ends:
        return text[: ends[-1]]
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut + "…"
