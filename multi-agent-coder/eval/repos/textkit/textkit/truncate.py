"""Truncation."""


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    """Shorten ``text`` so the result, suffix included, is at most ``limit`` chars."""
    if limit < len(suffix):
        raise ValueError("limit must be at least the suffix length")
    if len(text) <= limit:
        return text
    return text[: limit - len(suffix)].rstrip() + suffix
