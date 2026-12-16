"""Time-to-live cache with an injectable clock."""
import time
from collections.abc import Callable
from typing import Any, Hashable


class TTLCache:
    def __init__(self, ttl: float, clock: Callable[[], float] = time.monotonic) -> None:
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        self.ttl = ttl
        self._clock = clock
        self._data: dict[Hashable, tuple[float, Any]] = {}

    def set(self, key: Hashable, value: Any) -> None:
        self._data[key] = (self._clock(), value)

    def get(self, key: Hashable, default: Any = None) -> Any:
        """An entry expires once ``ttl`` seconds have elapsed since it was set."""
        item = self._data.get(key)
        if item is None:
            return default
        stored_at, value = item
        if self._clock() - stored_at >= self.ttl:
            del self._data[key]
            return default
        return value

    def __len__(self) -> int:
        return len(self._data)
