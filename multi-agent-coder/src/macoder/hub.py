"""The agents' side of MCP: connect to the tool servers, expose their tools, route calls.

Two transports, one protocol. ``memory`` runs each server in-process (fast, used for
evaluation); ``stdio`` starts each as a subprocess, the way an external MCP server
runs. Either way every call is a real MCP request.
"""
from __future__ import annotations

import os
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from typing import Any, Callable

from mcp.client.client import Client
from mcp.client.stdio import StdioServerParameters


@dataclass
class ServerSpec:
    name: str
    factory: Callable[[], Any]                       # builds the MCPServer for the memory transport
    stdio_args: list[str]                            # args to `python -m macoder.mcp_servers`
    expose: list[str] | None = None                  # tools agents may see; None = all
    env: dict[str, str] = field(default_factory=dict)


class ToolHub:
    def __init__(self, specs: list[ServerSpec], transport: str = "memory", call_timeout_s: float = 180) -> None:
        self.specs = specs
        self.transport = transport
        self.call_timeout_s = call_timeout_s
        self._tools: dict[str, tuple[str, Client, Any]] = {}
        self._stack = AsyncExitStack()

    async def __aenter__(self) -> ToolHub:
        for spec in self.specs:
            if self.transport == "stdio":
                env = {k: v for k, v in os.environ.items() if k.startswith("MACODER_") or k in ("PATH", "HOME", "LANG")}
                target = StdioServerParameters(command=sys.executable, args=["-m", "macoder.mcp_servers", *spec.stdio_args],
                                               env={**env, **spec.env})
            else:
                target = spec.factory()
            client = await self._stack.enter_async_context(Client(target, read_timeout_seconds=self.call_timeout_s))
            for tool in (await client.list_tools()).tools:
                if spec.expose is None or tool.name in spec.expose:
                    if tool.name in self._tools:
                        raise ValueError(f"tool name {tool.name!r} is offered by two servers")
                    self._tools[tool.name] = (spec.name, client, tool)
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._stack.aclose()

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self, names: list[str]) -> list[dict[str, Any]]:
        """Anthropic tool definitions for the named tools that exist (missing servers are skipped)."""
        out = []
        for name in names:
            if name in self._tools:
                _, _, tool = self._tools[name]
                out.append({"name": tool.name, "description": tool.description or "", "input_schema": tool.input_schema})
        return out

    def server_of(self, name: str) -> str:
        return self._tools[name][0] if name in self._tools else ""

    async def call(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        """Call a tool. A failing tool or server returns an error result instead of raising."""
        if name not in self._tools:
            return f"unknown tool: {name}", True
        _, client, _ = self._tools[name]
        try:
            result = await client.call_tool(name, args)
        except Exception as exc:  # transport errors, timeouts: report to the model, keep the run alive
            return f"tool call failed: {type(exc).__name__}: {exc}", True
        text = "\n".join(getattr(c, "text", "") for c in result.content if getattr(c, "type", "") == "text")
        return text or "(no output)", bool(result.is_error)
