"""Expected tool failures must reach the model with their message.

MCP 2.x shows the text of a ``ToolError`` to the client but hides other
exceptions behind a generic "Error executing tool". Bad paths, rejected
commands and refused approvals are expected, and the agent needs to read why.
"""
from __future__ import annotations

import functools
from collections.abc import Callable
from typing import TypeVar

from mcp.server.mcpserver.exceptions import ToolError

F = TypeVar("F", bound=Callable)
EXPECTED = (ValueError, PermissionError, OSError, KeyError)


def expected_errors(fn: F) -> F:
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except EXPECTED as exc:
            raise ToolError(str(exc)) from exc

    return wrapper  # type: ignore[return-value]
