"""Read ``.env`` files."""
import re

_COMMENT = re.compile(r"\s+#")


def parse_dotenv(text: str) -> dict[str, str]:
    """Parse the ``KEY=value`` lines of a ``.env`` file."""
    env: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"not KEY=value: {line!r}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        else:
            value = _COMMENT.split(value, maxsplit=1)[0]
        env[key.strip()] = value
    return env
