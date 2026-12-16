"""Compact durations like ``1h30m`` or ``2d4h``."""
import re
from datetime import timedelta

_PART = re.compile(r"(\d+)([dhms])")
_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}


def parse_duration(text: str) -> timedelta:
    """Parse ``"1h30m"``-style text. Anything that is not a number+unit pair is an error."""
    text = text.strip().lower()
    if not text:
        raise ValueError("empty duration")
    matches = list(_PART.finditer(text))
    if "".join(m.group(0) for m in matches) != text:
        raise ValueError(f"invalid duration: {text!r}")
    seconds = sum(int(m.group(1)) * _UNITS[m.group(2)] for m in matches)
    return timedelta(seconds=seconds)


def format_duration(td: timedelta) -> str:
    """Inverse of parse_duration, largest units first, zero parts skipped."""
    total = int(td.total_seconds())
    if total == 0:
        return "0s"
    out = []
    for unit, size in _UNITS.items():
        qty, total = divmod(total, size)
        if qty:
            out.append(f"{qty}{unit}")
    return "".join(out)
