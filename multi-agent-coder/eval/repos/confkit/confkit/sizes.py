"""Sizes like ``10MB`` in config values."""
import re

_UNITS = {"": 1, "b": 1, "kb": 1024, "mb": 1024**2, "gb": 1024**3}
_SIZE = re.compile(r"(\d+)\s*([a-z]*)")


def parse_size(text: str) -> int:
    """Number of bytes in ``text``, e.g. ``"512KB"``."""
    m = _SIZE.fullmatch(text.strip().lower())
    if not m or m.group(2) not in _UNITS:
        raise ValueError(f"invalid size: {text!r}")
    return int(m.group(1)) * _UNITS[m.group(2)]
