"""Shell-style ``${VAR}`` and ``${VAR:-default}`` interpolation; ``$$`` is a literal ``$``."""
import re
from collections.abc import Mapping

_TOKEN = re.compile(r"\$\$|\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


class MissingVariable(KeyError):
    pass


def interpolate(text: str, env: Mapping[str, str]) -> str:
    """Replace variables from ``env``.

    Like the shell, ``${VAR:-default}`` uses the default when VAR is unset
    *or empty*. ``${VAR}`` with VAR unset raises MissingVariable.
    """

    def repl(m: re.Match) -> str:
        if m.group(0) == "$$":
            return "$"
        name, default = m.group(1), m.group(2)
        value = env.get(name)
        if default is not None and not value:
            return default
        if value is None:
            raise MissingVariable(name)
        return value

    return _TOKEN.sub(repl, text)
