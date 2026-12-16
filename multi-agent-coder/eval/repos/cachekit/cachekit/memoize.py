"""Memoization backed by LRUCache."""
import functools
from collections.abc import Callable
from typing import Any, NamedTuple

from .lru import LRUCache

_MISSING = object()


class CacheInfo(NamedTuple):
    hits: int
    misses: int
    size: int


def _make_key(args: tuple, kwargs: dict) -> tuple:
    # Keyword order must not matter: f(a=1, b=2) and f(b=2, a=1) share a key.
    return args + tuple(sorted(kwargs.items()))


def memoize(maxsize: int = 128) -> Callable:
    def decorator(fn: Callable) -> Callable:
        cache = LRUCache(maxsize)
        stats = {"hits": 0, "misses": 0}

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _make_key(args, kwargs)
            value = cache.get(key, _MISSING)
            if value is not _MISSING:
                stats["hits"] += 1
                return value
            stats["misses"] += 1
            value = fn(*args, **kwargs)
            cache.put(key, value)
            return value

        def cache_info() -> CacheInfo:
            return CacheInfo(stats["hits"], stats["misses"], len(cache))

        def cache_clear() -> None:
            """Empty the cache and reset the statistics."""
            cache.clear()
            stats["hits"] = 0
            stats["misses"] = 0

        wrapper.cache_info = cache_info
        wrapper.cache_clear = cache_clear
        return wrapper

    return decorator
