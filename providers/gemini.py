"""Google Gemini provider: genuine function/tool calling with google-genai.

Gemini's format differs from Groq's: tool calls arrive as "function_call"
parts inside the model reply, and results go back as "function_response"
parts. The validate -> execute -> reply loop is otherwise identical.
"""

from __future__ import annotations

from providers.common import MAX_TOOL_ROUNDS, SYSTEM_PROMPT, ProviderError, classify_error
from tools.parcel_tools import GEMINI_FUNCTION_DECLARATIONS, execute_tool
from utils.validation import scrub_secrets

DEFAULT_MODEL = "gemini-2.5-flash"
SUGGESTED_MODELS = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]


def _make_client(api_key: str):
    from google.genai import Client

    return Client(api_key=api_key)


def _config():
    from google.genai import types

    return types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[{"function_declarations": GEMINI_FUNCTION_DECLARATIONS}],
        temperature=0.2,
    )


def test_connection(api_key: str, model: str, client=None) -> tuple[bool, str]:
    """Send a tiny request to confirm the key and model work."""
    if not api_key.strip():
        return False, "No API key provided."
    try:
        client = client or _make_client(api_key)
        client.models.generate_content(
            model=model,
            contents="Reply with the single word: ready",
            config=_config(),
        )
        return True, f"Connected to Gemini model '{model}'."
    except Exception as exc:
        err = classify_error(exc, api_key)
        return False, err.args[0]


def _function_calls(response) -> list:
    """Extract function_call parts from a Gemini response, defensively."""
    try:
        parts = response.candidates[0].content.parts or []
    except Exception:
        return []
    calls = []
    for part in parts:
        call = getattr(part, "function_call", None)
        if call is not None and getattr(call, "name", None):
            calls.append(call)
    return calls


def _response_text(response) -> str:
    try:
        text = response.text
    except Exception:
        text = None
    if text:
        return text.strip()
    try:
        parts = response.candidates[0].content.parts or []
        return "".join(getattr(p, "text", "") or "" for p in parts).strip()
    except Exception:
        return ""


def chat(api_key: str, model: str, history: list[dict], client=None) -> dict:
    """Run one full turn, including any tool calls, and return the reply.

    *history* is a list of {"role": "user"|"assistant", "content": str}.
    Returns {"text": str, "tool_results": [{"name", "arguments", "result"}]}.
    """
    if not api_key.strip():
        raise ProviderError("No Gemini API key is set. Add your key in Provider settings.", kind="missing_key")
    from google.genai import types

    client = client or _make_client(api_key)
    contents = [
        types.Content(role=m["role"], parts=[types.Part(text=m["content"])]) for m in history
    ]
    tool_results: list[dict] = []

    for _round in range(MAX_TOOL_ROUNDS + 1):
        try:
            response = client.models.generate_content(model=model, contents=contents, config=_config())
        except Exception as exc:
            raise classify_error(exc, api_key) from None

        calls = _function_calls(response)
        if not calls:
            text = _response_text(response)
            if not text:
                raise ProviderError("Gemini returned an empty response.", kind="malformed_response")
            return {"text": text, "tool_results": tool_results}

        if _round >= MAX_TOOL_ROUNDS:
            raise ProviderError(
                "The assistant kept asking for more tool calls than allowed, so the turn was stopped. Try rephrasing your question.",
                kind="tool_loop_limit",
            )

        # Keep the model's exact reply (preserves any thought signatures),
        # then answer every function call with a function_response part.
        try:
            contents.append(response.candidates[0].content)
        except Exception:
            raise ProviderError("Gemini returned an unexpected response shape.", kind="malformed_response") from None

        response_parts = []
        for call in calls:
            name = call.name
            raw_args = getattr(call, "args", None)
            arguments = dict(raw_args) if isinstance(raw_args, dict) else None
            if arguments is None:
                # google-genai may hand back a mapping-like object.
                try:
                    arguments = dict(raw_args) if raw_args is not None else None
                except Exception:
                    arguments = None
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
            response_parts.append(
                types.Part.from_function_response(name=name, response={"result": result})
            )
        contents.append(types.Content(role="user", parts=response_parts))

    raise ProviderError("The assistant did not finish within the allowed number of steps.", kind="tool_loop_limit")
