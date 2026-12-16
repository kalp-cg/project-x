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

## Cache keys
Keys are built only with `keys.make_key` and look like `<namespace>:v<KEY_VERSION>:<part>:…`, for
example `user:v1:42`. `KEY_VERSION` is a constant in `cachekit/keys.py`, starting at 1. Bump it
whenever the shape of a cached value changes, so new code never reads entries written by old code.
Namespaces never contain `:`.

## Retries
Backoff is exponential with full jitter: the ceiling starts at 0.5 s and doubles with every
attempt, the wait is a uniform random number between 0 and the ceiling, and the ceiling never
exceeds 30 s (`MAX_DELAY` in `retry.py`).

## Metrics
A ratio with no data, such as a hit ratio before any lookup, is reported as `0.0`: never `None`,
`NaN` or an exception, so dashboards always get a number.

## Size-bounded caches
`SizedCache.put` stores a value only if it fits in the cache at all. A value larger than
`max_bytes` is not stored, evicts nothing, and `put` returns `False`; callers treat that as "not
cached", not as an error.

## HTTP caching
A `max_age` of 0 or less means the response must never be stored anywhere, so the header is
exactly `no-store` (`max-age=0` still lets proxies keep a copy). Otherwise private responses get
`private, max-age=N` and public ones `public, max-age=N, stale-while-revalidate=60`.
