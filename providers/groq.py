"""Groq provider: genuine function/tool calling with the official SDK.

Flow (the shared pattern both providers follow):
1. Send the conversation plus tool definitions to the model.
2. If the reply asks for tools, validate and run them with execute_tool().
3. Send the tool results back as role="tool" messages.
4. Repeat until the model answers in plain text (hard-capped rounds).
"""

from __future__ import annotations

import json

from providers.common import MAX_TOOL_ROUNDS, SYSTEM_PROMPT, ProviderError, classify_error
from tools.parcel_tools import TOOL_DEFINITIONS, execute_tool
from utils.validation import scrub_secrets

DEFAULT_MODEL = "llama-3.3-70b-versatile"
SUGGESTED_MODELS = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "qwen-qwen3-32b"]


def _make_client(api_key: str):
    from groq import Groq

    return Groq(api_key=api_key)


def test_connection(api_key: str, model: str, client=None) -> tuple[bool, str]:
    """Send a tiny request to confirm the key and model work."""
    if not api_key.strip():
        return False, "No API key provided."
    try:
        client = client or _make_client(api_key)
        client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with the single word: ready"}],
            max_tokens=5,
        )
        return True, f"Connected to Groq model '{model}'."
    except Exception as exc:
        err = classify_error(exc, api_key)
        return False, err.args[0]


def _parse_arguments(raw: object) -> dict | None:
    """Groq sends function arguments as a JSON string; tolerate dicts too."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except (json.JSONDecodeError, TypeError):
            return None
    return None


def chat(api_key: str, model: str, history: list[dict], client=None) -> dict:
    """Run one full turn, including any tool calls, and return the reply.

    *history* is a list of {"role": "user"|"assistant", "content": str}.
    Returns {"text": str, "tool_results": [{"name", "arguments", "result"}]}.
    """
    if not api_key.strip():
        raise ProviderError("No Groq API key is set. Add your key in Provider settings.", kind="missing_key")
    client = client or _make_client(api_key)
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend({"role": m["role"], "content": m["content"]} for m in history)
    tool_results: list[dict] = []

    for _round in range(MAX_TOOL_ROUNDS + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0.2,
            )
        except Exception as exc:
            raise classify_error(exc, api_key) from None

        try:
            message = response.choices[0].message
        except Exception:
            raise ProviderError("Groq returned an unexpected response shape.", kind="malformed_response") from None

        tool_calls = getattr(message, "tool_calls", None) or []
        if not tool_calls:
            return {"text": (getattr(message, "content", None) or "").strip(), "tool_results": tool_results}

        if _round >= MAX_TOOL_ROUNDS:
            raise ProviderError(
                "The assistant kept asking for more tool calls than allowed, so the turn was stopped. Try rephrasing your question.",
                kind="tool_loop_limit",
            )

        # Record the assistant's tool-call message, then one tool reply per call.
        messages.append(
            {
                "role": "assistant",
                "content": getattr(message, "content", None) or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in tool_calls
                ],
            }
        )
        for tc in tool_calls:
            name = getattr(tc.function, "name", "")
            arguments = _parse_arguments(getattr(tc.function, "arguments", ""))
            if arguments is None:
                result = {
                    "ok": False,
                    "error": "malformed_arguments",
                    "message": f"Tool '{name}' received malformed arguments from the model and was not run.",
                }
                recorded_args: dict = {}
            else:
                result = execute_tool(name, arguments)
                recorded_args = arguments
            tool_results.append({"name": name, "arguments": recorded_args, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": name,
                    "content": json.dumps(result),
                }
            )

    raise ProviderError("The assistant did not finish within the allowed number of steps.", kind="tool_loop_limit")
