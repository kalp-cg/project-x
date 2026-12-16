"""LLM access (async): one small interface, a Claude implementation, and a scripted fake for tests."""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

# USD per million tokens: (input, output, cache read). Cache writes (5 min TTL) bill at 1.25x input.
# Check https://claude.com/pricing before quoting numbers; these are list prices as of Dec 2026.
PRICING: dict[str, tuple[float, float, float]] = {
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "scripted": (0.0, 0.0, 0.0),
}
# Models that accept server-side refusal fallbacks in the "default" form.
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5"}


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0

    def cost(self, model: str) -> float:
        price_in, price_out, price_cached = PRICING.get(model, PRICING["claude-opus-5-5"])
        return (
            self.input_tokens * price_in
            + self.cache_write_tokens * price_in * 1.25
            + self.cache_read_tokens * price_cached
            + self.output_tokens * price_out
        ) / 1_000_000


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class LLMResponse:
    content: list[Any]                 # sent back verbatim as the assistant turn
    text: str
    tool_calls: list[ToolCall]
    stop_reason: str
    usage: Usage
    model: str                         # the model that actually answered
    latency_s: float = 0.0

    @property
    def cost(self) -> float:
        return self.usage.cost(self.model)


class LLMRefusal(RuntimeError):
    pass


class LLM:
    model: str

    async def complete(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        output_schema: dict[str, Any] | None = None,
        max_tokens: int = 16000,
    ) -> LLMResponse:
        raise NotImplementedError


class ClaudeLLM(LLM):
    """Claude through the official SDK, with prompt caching and effort control.

    Server-side refusal fallbacks are on by default for the models that support
    them. ``LLMResponse.model`` records which model actually answered, so a
    fallback never silently mixes models in the results.
    """

    def __init__(self, model: str, effort: str = "medium", fallbacks: bool = True, client: Any = None) -> None:
        import anthropic

        self.model = model
        self.effort = effort
        self.fallbacks = fallbacks and model in _FALLBACK_MODELS
        self._client = client or anthropic.AsyncAnthropic(max_retries=4)

    async def complete(self, system, messages, tools=None, output_schema=None, max_tokens=16000) -> LLMResponse:
        output_config: dict[str, Any] = {"effort": self.effort}
        if output_schema:
            output_config["format"] = {"type": "json_schema", "schema": output_schema}
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
            "output_config": output_config,
            "cache_control": {"type": "ephemeral"},
        }
        if tools:
            kwargs["tools"] = tools
        if self.fallbacks:
            kwargs["betas"] = ["server-side-fallback-2026-07-01"]
            kwargs["fallbacks"] = "default"
        start = time.monotonic()
        resp = await self._client.beta.messages.create(**kwargs)
        latency = time.monotonic() - start
        if resp.stop_reason == "refusal":
            category = getattr(resp.stop_details, "category", None) if resp.stop_details else None
            raise LLMRefusal(f"model declined the request (category={category})")
        u = resp.usage
        usage = Usage(
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in resp.content if b.type == "tool_use"]
        return LLMResponse(list(resp.content), text, calls, resp.stop_reason or "", usage, resp.model, latency)


# --- test double ------------------------------------------------------------

Policy = Callable[[str, list[dict[str, Any]], list[dict[str, Any]] | None], "LLMResponse | str | list[ToolCall]"]


class ScriptedLLM(LLM):
    """Deterministic stand-in for tests and offline demos.

    ``policy(system, messages, tools)`` returns either a string (final text),
    a list of ToolCall, or a full LLMResponse.
    """

    model = "scripted"

    def __init__(self, policy: Policy) -> None:
        self.policy = policy
        self.calls = 0

    async def complete(self, system, messages, tools=None, output_schema=None, max_tokens=16000) -> LLMResponse:
        self.calls += 1
        out = self.policy(system, messages, tools)
        if isinstance(out, LLMResponse):
            return out
        usage = Usage(input_tokens=sum(len(json.dumps(m, default=str)) for m in messages) // 4, output_tokens=50)
        if isinstance(out, str):
            return LLMResponse([{"type": "text", "text": out}], out, [], "end_turn", usage, self.model)
        content = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in out]
        return LLMResponse(content, "", list(out), "tool_use", usage, self.model)


def make_llm(model: str, effort: str = "medium", fallbacks: bool = True) -> LLM:
    return ClaudeLLM(model, effort=effort, fallbacks=fallbacks)
