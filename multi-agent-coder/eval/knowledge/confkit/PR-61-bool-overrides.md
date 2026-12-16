# PR #61: boolean overrides

Issue: APP_DEBUG=false turned debug on.
Cause: coerce_like used bool(raw), and bool("false") is True.
Fix: route booleans through to_bool, and test isinstance(existing, bool) before int.
