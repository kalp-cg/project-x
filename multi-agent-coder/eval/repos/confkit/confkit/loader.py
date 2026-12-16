"""Build the final config: interpolate strings, then apply APP_ environment overrides.

``APP_DB__PORT=5433`` sets ``config["db"]["port"]``: a double underscore
separates nesting levels, so single underscores can appear in key names
(``APP_LOG_LEVEL`` -> ``config["log_level"]``). Overrides are coerced to the
type of the value they replace.
"""
from collections.abc import Mapping
from typing import Any

from .coerce import coerce_like
from .interpolate import interpolate

PREFIX = "APP_"


def _interpolate_all(value: Any, env: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        return interpolate(value, env)
    if isinstance(value, dict):
        return {k: _interpolate_all(v, env) for k, v in value.items()}
    if isinstance(value, list):
        return [_interpolate_all(v, env) for v in value]
    return value


def load(config: dict[str, Any], env: Mapping[str, str]) -> dict[str, Any]:
    result = _interpolate_all(config, env)
    for name, raw in sorted(env.items()):
        if not name.startswith(PREFIX):
            continue
        path = [part.lower() for part in name[len(PREFIX):].split("__")]
        node = result
        for part in path[:-1]:
            node = node.setdefault(part, {})
        leaf = path[-1]
        node[leaf] = coerce_like(node[leaf], raw) if leaf in node else raw
    return result
