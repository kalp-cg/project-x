"""An LRU cache bounded by the total size of its values."""
from collections import OrderedDict
from typing import Hashable


class SizedCache:
    def __init__(self, max_bytes: int) -> None:
        if max_bytes < 1:
            raise ValueError("max_bytes must be >= 1")
        self.max_bytes = max_bytes
        self.used = 0
        self._data: OrderedDict[Hashable, bytes] = OrderedDict()

    def __len__(self) -> int:
        return len(self._data)

    def get(self, key: Hashable, default: bytes | None = None) -> bytes | None:
        if key not in self._data:
            return default
        self._data.move_to_end(key)
        return self._data[key]

    def put(self, key: Hashable, value: bytes) -> bool:
        """Store ``value``, evicting least recently used entries to make room. Returns True if stored."""
        size = len(value)
        if size > self.max_bytes:
            return False
        if key in self._data:
            self.used -= len(self._data.pop(key))
        while self.used + size > self.max_bytes:
            _, old = self._data.popitem(last=False)
            self.used -= len(old)
        self._data[key] = value
        self.used += size
        return True
