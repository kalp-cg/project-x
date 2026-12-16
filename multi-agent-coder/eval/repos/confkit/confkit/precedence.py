"""Combine every config source into the final config."""
from typing import Any

from .merge import deep_merge


def resolve(defaults: dict[str, Any], profile: dict[str, Any], env: dict[str, Any],
            cli: dict[str, Any]) -> dict[str, Any]:
    """The final config from defaults, the profile file, environment overrides and command-line flags."""
    result: dict[str, Any] = {}
    for layer in (defaults, profile, env, cli):
        result = deep_merge(result, layer)
    return result
