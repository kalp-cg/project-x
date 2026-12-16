# PR #203: rate limiter burst after idle

Incident: after a quiet night the API accepted thousands of requests in one second.
Cause: refill added elapsed * rate without a cap.
Fix: tokens = min(capacity, tokens + elapsed * rate). Test: test_refill_never_exceeds_capacity.
