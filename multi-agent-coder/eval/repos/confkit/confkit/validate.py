"""Check a config against a simple schema."""
from typing import Any


class ConfigError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def validate(config: dict[str, Any], schema: dict[str, type]) -> None:
    """Check that every schema key is present with the right type."""
    problems = []
    for key, typ in schema.items():
        if key not in config:
            problems.append(f"missing: {key}")
        elif not isinstance(config[key], typ) or (typ is int and isinstance(config[key], bool)):
            problems.append(f"{key}: expected {typ.__name__}")
    if problems:
        raise ConfigError(problems)
