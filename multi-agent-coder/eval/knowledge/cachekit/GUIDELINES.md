# cachekit guidelines

## LRU
Both `get` and `put` mark a key as most recently used. Updating a key that is already
present must never evict another key, even when the cache is full.

## Expiry
An entry is expired once `ttl` seconds have elapsed since it was set (`elapsed >= ttl`).
Clocks are injected (`clock=`) so tests never sleep.

## Rate limiting
A token bucket never holds more than `capacity` tokens, however long it was idle.

## Memoize
Cache keys are built from positional args plus keyword args sorted by name, so argument
order does not matter. `cache_clear()` empties the cache *and* resets hits and misses.
