"""The Claude client builds a valid request and parses the response; no network, no key."""
import json

import anthropic
import httpx2
import pytest

from bugbench.llm import ClaudeLLM, LLMRefusal, Usage

RESPONSE = {
    "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
    "content": [
        {"type": "text", "text": "Looking."},
        {"type": "tool_use", "id": "toolu_1", "name": "read_file", "input": {"path": "a.py"}},
    ],
    "stop_reason": "tool_use", "stop_sequence": None,
    "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 5000,
              "cache_creation_input_tokens": 0},
}


def make(response: dict, seen: list):
    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=response)
    client = anthropic.Anthropic(api_key="test", http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
    return ClaudeLLM("claude-opus-5-5", effort="high", client=client)


def test_request_shape_and_parsing():
    seen = []
    llm = make(RESPONSE, seen)
    tools = [{"name": "read_file", "description": "x", "input_schema": {"type": "object", "properties": {}}}]
    out = llm.complete("sys", [{"role": "user", "content": "hi"}], tools)

    body = json.loads(seen[0].content)
    assert body["model"] == "claude-opus-5-5"
    assert body["output_config"] == {"effort": "high"}
    assert body["cache_control"] == {"type": "ephemeral"}
    assert body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in seen[0].headers["anthropic-beta"]
    assert "thinking" not in body and "temperature" not in body

    assert out.text == "Looking."
    assert out.tool_calls[0].name == "read_file" and out.tool_calls[0].input == {"path": "a.py"}
    assert out.usage.cache_read_tokens == 5000
    # 1000 in * $4 + 200 out * $20 + 5000 cached * $0.20, per million
    assert out.cost == pytest.approx((1000 * 4 + 200 * 20 + 5000 * 0.20) / 1e6)


def test_structured_output_request():
    seen = []
    llm = make({**RESPONSE, "content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn"}, seen)
    llm.complete("sys", [{"role": "user", "content": "hi"}], output_schema={"type": "object"})
    body = json.loads(seen[0].content)
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": {"type": "object"}}


def test_refusal_raises():
    seen = []
    llm = make({**RESPONSE, "content": [], "stop_reason": "refusal",
                "stop_details": {"type": "refusal", "category": "cyber", "explanation": None}}, seen)
    with pytest.raises(LLMRefusal):
        llm.complete("sys", [{"role": "user", "content": "hi"}])


def test_haiku_gets_no_fallback_param():
    client = anthropic.Anthropic(api_key="test")
    assert ClaudeLLM("claude-haiku-5-5", client=client).fallbacks is False


def test_cost_uses_served_model_prices():
    assert Usage(input_tokens=1_000_000).cost("claude-sonnet-5-5") == pytest.approx(2.0)
