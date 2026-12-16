"""HTTP caching headers."""


def cache_control(max_age: int, private: bool = False) -> str:
    """The Cache-Control header value for a response that may be cached for ``max_age`` seconds."""
    if max_age <= 0:
        return "no-store"
    if private:
        return f"private, max-age={max_age}"
    return f"public, max-age={max_age}, stale-while-revalidate=60"
