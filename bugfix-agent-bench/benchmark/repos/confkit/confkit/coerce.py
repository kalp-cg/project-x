"""Turn environment strings into typed values."""
from typing import Any

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def to_bool(value: str) -> bool:
    """Parse a boolean, case-insensitively. Unknown words are an error."""
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise ValueError(f"not a boolean: {value!r}")


def to_list(value: str, sep: str = ",") -> list[str]:
    """Split on ``sep``, strip items, and drop empty ones."""
    return [item.strip() for item in value.split(sep) if item.strip()]


def coerce_like(existing: Any, raw: str) -> Any:
    """Convert ``raw`` to the type of ``existing`` (bool, int, float, list or str)."""
    if isinstance(existing, bool):
        return to_bool(raw)
    if isinstance(existing, int):
        return int(raw)
    if isinstance(existing, float):
        return float(raw)
    if isinstance(existing, list):
        return to_list(raw)
    return raw
