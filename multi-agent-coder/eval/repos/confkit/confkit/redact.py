"""Make a config safe to log."""
from typing import Any

SENSITIVE = ("password", "secret", "token", "key")


def redact(config: dict[str, Any]) -> dict[str, Any]:
    """A copy of ``config`` with sensitive values replaced by ``***``."""
    out: dict[str, Any] = {}
    for name, value in config.items():
        if any(word in name.lower() for word in SENSITIVE):
            out[name] = "***"
        elif isinstance(value, dict):
            out[name] = redact(value)
        else:
            out[name] = value
    return out
