"""The async Claude client builds a valid request and parses the response; no network, no key."""
import json

import anthropic
import anyio
import httpx2
import pytest

from macoder.llm import ClaudeLLM, LLMRefusal

RESPONSE = {
    "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
    "content": [
        {"type": "text", "text": "Looking."},
        {"type": "tool_use", "id": "toolu_1", "name": "search_docs", "input": {"query": "rounding"}},
    ],
    "stop_reason": "tool_use", "stop_sequence": None,
    "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 5000,
              "cache_creation_input_tokens": 0},
}


def make(response: dict, seen: list, model="claude-opus-5-5"):
    async def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=response)
    client = anthropic.AsyncAnthropic(api_key="test",
                                      http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)))
    return ClaudeLLM(model, effort="high", client=client)


def complete(llm, **kw):
    return anyio.run(lambda: llm.complete("sys", [{"role": "user", "content": "hi"}], **kw))


def test_request_shape_and_parsing():
    seen = []
    tools = [{"name": "search_docs", "description": "x", "input_schema": {"type": "object", "properties": {}}}]
    out = complete(make(RESPONSE, seen), tools=tools)
    body = json.loads(seen[0].content)
    assert body["model"] == "claude-opus-5-5" and body["output_config"] == {"effort": "high"}
    assert body["cache_control"] == {"type": "ephemeral"} and body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in seen[0].headers["anthropic-beta"]
    assert "thinking" not in body and "temperature" not in body and "tool_choice" not in body
    assert out.tool_calls[0].input == {"query": "rounding"}
    assert out.cost == pytest.approx((1000 * 4 + 200 * 20 + 5000 * 0.20) / 1e6)


def test_reviewer_structured_output():
    seen = []
    verdict = {"verdict": "approve", "reasons": [], "citations": []}
    out = complete(make({**RESPONSE, "content": [{"type": "text", "text": json.dumps(verdict)}],
                         "stop_reason": "end_turn"}, seen), output_schema={"type": "object"})
    assert json.loads(seen[0].content)["output_config"]["format"] == {"type": "json_schema", "schema": {"type": "object"}}
    assert json.loads(out.text) == verdict


def test_haiku_gets_no_fallbacks():
    seen = []
    complete(make(RESPONSE, seen, model="claude-haiku-5-5"))
    assert "fallbacks" not in json.loads(seen[0].content)


def test_refusal_raises():
    with pytest.raises(LLMRefusal):
        complete(make({**RESPONSE, "content": [], "stop_reason": "refusal"}, []))
