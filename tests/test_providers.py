"""Tool-calling loop tests with fake SDK clients — no network, no keys.

These verify the genuine loop logic: the model asks for a tool, the tool
runs, the result goes back, and the final text is returned. They also
cover multiple tool calls, malformed arguments, unknown tools, the
infinite-loop cap, and secret-free error messages.
"""

from types import SimpleNamespace

import pytest

from providers import gemini as gemini_provider
from providers import groq as groq_provider
from providers.common import ProviderError


# ---------------------------------------------------------------------------
# Fake Groq client
# ---------------------------------------------------------------------------


def _groq_message(content=None, tool_calls=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=tool_calls))])


def _groq_tool_call(name, arguments, call_id="call_1"):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))


class FakeGroqCompletions:
    """Returns scripted responses; then falls back to a plain-text reply."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.script:
            return self.script.pop(0)
        last_tool = [m for m in kwargs["messages"] if m.get("role") == "tool"]
        return _groq_message(content=f"Final answer after {len(last_tool)} tool result(s).")


class FakeGroqClient:
    def __init__(self, script):
        self.chat = SimpleNamespace(completions=FakeGroqCompletions(script))


def test_groq_single_tool_call_round_trip():
    client = FakeGroqClient([
        _groq_message(tool_calls=[_groq_tool_call("get_parcel_status", '{"tracking_number": "PP-2026-0002"}')]),
    ])
    reply = groq_provider.chat("test-key", "any-model", [{"role": "user", "content": "Where is PP-2026-0002?"}], client=client)
    assert reply["tool_results"][0]["result"]["status"] == "In transit"
    assert "Final answer" in reply["text"]
    # The tool result was actually sent back to the model.
    second_call_messages = client.chat.completions.calls[1]["messages"]
    tool_msgs = [m for m in second_call_messages if m.get("role") == "tool"]
    assert tool_msgs and "In transit" in tool_msgs[0]["content"]


def test_groq_multiple_tool_calls_in_one_turn():
    client = FakeGroqClient([
        _groq_message(tool_calls=[
            _groq_tool_call("get_parcel_status", '{"tracking_number": "PP-2026-0001"}', "c1"),
            _groq_tool_call("get_delivery_estimate", '{"tracking_number": "PP-2026-0001"}', "c2"),
            _groq_tool_call("get_parcel_history", '{"tracking_number": "PP-2026-0001"}', "c3"),
        ]),
    ])
    reply = groq_provider.chat("k", "m", [{"role": "user", "content": "Tell me everything"}], client=client)
    assert [t["name"] for t in reply["tool_results"]] == ["get_parcel_status", "get_delivery_estimate", "get_parcel_history"]
    assert all(t["result"]["ok"] for t in reply["tool_results"])


def test_groq_unknown_tool_and_malformed_arguments_do_not_crash():
    client = FakeGroqClient([
        _groq_message(tool_calls=[
            _groq_tool_call("run_arbitrary_code", "{}", "c1"),
            _groq_tool_call("get_parcel_status", "not json{", "c2"),
        ]),
    ])
    reply = groq_provider.chat("k", "m", [{"role": "user", "content": "hi"}], client=client)
    errors = [t["result"]["error"] for t in reply["tool_results"]]
    assert errors == ["unknown_tool", "malformed_arguments"]


def test_groq_tool_loop_is_capped():
    loop_forever = [
        _groq_message(tool_calls=[_groq_tool_call("search_parcels", '{"query": "Karachi"}', f"c{i}")])
        for i in range(20)
    ]
    client = FakeGroqClient(loop_forever)
    with pytest.raises(ProviderError) as excinfo:
        groq_provider.chat("k", "m", [{"role": "user", "content": "loop"}], client=client)
    assert excinfo.value.kind == "tool_loop_limit"


def test_groq_rate_limit_and_auth_errors_are_friendly_and_key_free():
    class RateLimited(Exception):
        status_code = 429

    class Exploding(FakeGroqCompletions):
        def create(self, **kwargs):
            raise RateLimited("slow down; your key is SECRETKEY123")

    client = SimpleNamespace(chat=SimpleNamespace(completions=Exploding([])))
    with pytest.raises(ProviderError) as excinfo:
        groq_provider.chat("SECRETKEY123", "m", [{"role": "user", "content": "hi"}], client=client)
    assert excinfo.value.kind == "rate_limit"
    assert "SECRETKEY123" not in str(excinfo.value)


def test_groq_missing_key_rejected_before_any_call():
    with pytest.raises(ProviderError):
        groq_provider.chat("", "m", [{"role": "user", "content": "hi"}], client=FakeGroqClient([]))


# ---------------------------------------------------------------------------
# Fake Gemini client
# ---------------------------------------------------------------------------


def _gemini_call(name, args):
    return SimpleNamespace(name=name, args=args)


def _gemini_response(calls=None, text=None):
    if calls:
        parts = [SimpleNamespace(function_call=c, text=None) for c in calls]
        content = SimpleNamespace(role="model", parts=parts)
        return SimpleNamespace(candidates=[SimpleNamespace(content=content)], text=None)
    parts = [SimpleNamespace(function_call=None, text=text)]
    content = SimpleNamespace(role="model", parts=parts)
    return SimpleNamespace(candidates=[SimpleNamespace(content=content)], text=text)


class FakeGeminiModels:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if self.script:
            return self.script.pop(0)
        return _gemini_response(text="Gemini final answer.")


class FakeGeminiClient:
    def __init__(self, script):
        self.models = FakeGeminiModels(script)


def test_gemini_single_and_multiple_tool_calls():
    client = FakeGeminiClient([
        _gemini_response(calls=[
            _gemini_call("get_parcel_status", {"tracking_number": "PP-2026-0004"}),
            _gemini_call("get_delivery_estimate", {"tracking_number": "PP-2026-0004"}),
        ]),
        _gemini_response(text="It arrives today."),
    ])
    reply = gemini_provider.chat("k", "m", [{"role": "user", "content": "When is PP-2026-0004 delivered?"}], client=client)
    assert [t["name"] for t in reply["tool_results"]] == ["get_parcel_status", "get_delivery_estimate"]
    assert reply["tool_results"][0]["result"]["status"] == "Out for delivery"
    assert reply["text"] == "It arrives today."
    # Second request carried function_response parts back to the model.
    second_contents = client.models.calls[1]["contents"]
    last = second_contents[-1]
    assert last.role == "user"
    assert all(p.function_response is not None for p in last.parts)


def test_gemini_tool_definitions_are_sent():
    client = FakeGeminiClient([_gemini_response(text="hello")])
    reply = gemini_provider.chat("k", "m", [{"role": "user", "content": "hi"}], client=client)
    config = client.models.calls[0]["config"]
    tool0 = config.tools[0]
    declared = tool0["function_declarations"] if isinstance(tool0, dict) else tool0.function_declarations
    declared = [d if isinstance(d, dict) else {"name": d.name} for d in declared]
    assert {d["name"] for d in declared} == {
        "get_parcel_status", "get_delivery_estimate", "get_parcel_history", "search_parcels",
    }
    assert reply["text"] == "hello"
    assert reply["tool_results"] == []


def test_gemini_unknown_tool_is_rejected_safely():
    client = FakeGeminiClient([
        _gemini_response(calls=[_gemini_call("evil_tool", {"x": 1})]),
    ])
    reply = gemini_provider.chat("k", "m", [{"role": "user", "content": "hi"}], client=client)
    assert reply["tool_results"][0]["result"]["error"] == "unknown_tool"
