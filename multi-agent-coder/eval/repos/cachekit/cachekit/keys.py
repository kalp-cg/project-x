"""Cache keys shared by every service that reads the cache."""

KEY_VERSION = 1


def make_key(namespace: str, *parts: object) -> str:
    """The cache key for ``parts`` in ``namespace``."""
    if not namespace or ":" in namespace:
        raise ValueError("namespace must be non-empty and contain no ':'")
    return ":".join([namespace, f"v{KEY_VERSION}", *map(str, parts)])
