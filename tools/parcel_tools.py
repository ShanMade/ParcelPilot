"""The four Python functions the LLM is allowed to call.

These are ordinary Python functions that read the fictional demonstration
database in ``data/parcels.py`` and return plain dictionaries. The same
functions are described to Gemini and Groq as "tools" (see
TOOL_DEFINITIONS / GEMINI_FUNCTION_DECLARATIONS below), which is how the
model learns when and how to ask for them. The model never runs code
itself — it only *requests* one of these functions, and
:func:`execute_tool` decides whether that request is allowed.
"""

from __future__ import annotations

from data.parcels import PARCELS, STATUS_PROGRESS
from utils.validation import normalize_tracking_number, validate_tracking_number


def _find_parcel(tracking_number: object) -> dict | None:
    normalized = normalize_tracking_number(tracking_number)
    if normalized is None:
        return None
    for parcel in PARCELS:
        if parcel["tracking_number"] == normalized:
            return parcel
    return None


def _not_found(tracking_number: object) -> dict:
    return {
        "ok": False,
        "error": "parcel_not_found",
        "message": (
            f"No parcel with tracking number '{tracking_number}' exists in the "
            "ParcelPilot demonstration database. ParcelPilot only knows the "
            "fictional sample parcels — it cannot look up real courier shipments. "
            "Suggest a sample tracking number such as PP-2026-0002."
        ),
    }


def get_parcel_status(tracking_number: str) -> dict:
    """Return the current status and location of one parcel."""
    check = validate_tracking_number(tracking_number)
    if not check["ok"]:
        return check
    parcel = _find_parcel(check["tracking_number"])
    if parcel is None:
        return _not_found(check["tracking_number"])
    return {
        "ok": True,
        "tracking_number": parcel["tracking_number"],
        "recipient_name": parcel["recipient_name"],
        "status": parcel["status"],
        "current_location": parcel["current_location"],
        "last_updated": parcel["last_updated"],
        "progress_percent": STATUS_PROGRESS.get(parcel["status"], 0),
    }


def get_delivery_estimate(tracking_number: str) -> dict:
    """Return the estimated delivery date of one parcel."""
    check = validate_tracking_number(tracking_number)
    if not check["ok"]:
        return check
    parcel = _find_parcel(check["tracking_number"])
    if parcel is None:
        return _not_found(check["tracking_number"])
    return {
        "ok": True,
        "tracking_number": parcel["tracking_number"],
        "status": parcel["status"],
        "origin": parcel["origin"],
        "destination": parcel["destination"],
        "estimated_delivery_date": parcel["estimated_delivery_date"],
        "last_updated": parcel["last_updated"],
    }


def get_parcel_history(tracking_number: str) -> dict:
    """Return the full delivery-history event list of one parcel."""
    check = validate_tracking_number(tracking_number)
    if not check["ok"]:
        return check
    parcel = _find_parcel(check["tracking_number"])
    if parcel is None:
        return _not_found(check["tracking_number"])
    return {
        "ok": True,
        "tracking_number": parcel["tracking_number"],
        "recipient_name": parcel["recipient_name"],
        "status": parcel["status"],
        "history": parcel["history"],
    }


def search_parcels(query: str) -> dict:
    """Search the demonstration database by tracking number or sample fields.

    Matches tracking numbers (with or without hyphens), recipient names,
    origins, destinations, current locations and statuses. Matching is
    case-insensitive substring matching, which is plenty for 8 records.
    """
    if not isinstance(query, str) or not query.strip():
        return {
            "ok": False,
            "error": "missing_query",
            "message": "No search query was provided. Ask for a tracking number, recipient name, city, or status.",
        }
    needle = query.strip().lower()
    compact_needle = needle.replace("-", "").replace(" ", "")
    matches: list[dict] = []
    for parcel in PARCELS:
        fields = [
            parcel["tracking_number"],
            parcel["recipient_name"],
            parcel["origin"],
            parcel["destination"],
            parcel["current_location"],
            parcel["status"],
        ]
        haystack = " ".join(fields).lower()
        compact_haystack = parcel["tracking_number"].replace("-", "").lower()
        if needle in haystack or compact_needle in compact_haystack:
            matches.append(
                {
                    "tracking_number": parcel["tracking_number"],
                    "recipient_name": parcel["recipient_name"],
                    "origin": parcel["origin"],
                    "destination": parcel["destination"],
                    "status": parcel["status"],
                    "current_location": parcel["current_location"],
                    "estimated_delivery_date": parcel["estimated_delivery_date"],
                }
            )
    return {"ok": True, "query": query.strip(), "count": len(matches), "results": matches}


# ---------------------------------------------------------------------------
# Tool definitions told to the LLM providers.
#
# TOOL_DEFINITIONS uses the OpenAI/Groq JSON format. GEMINI_FUNCTION_
# DECLARATIONS uses Google's function-declaration dict format. Both describe
# exactly the same four functions — only the envelope differs, which is why
# each provider module has a small translation layer.
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_parcel_status",
            "description": "Get the current status and current location of one fictional ParcelPilot parcel by its tracking number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {
                        "type": "string",
                        "description": "Tracking number such as PP-2026-0002.",
                    }
                },
                "required": ["tracking_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_delivery_estimate",
            "description": "Get the estimated delivery date (and route) of one fictional ParcelPilot parcel by its tracking number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {
                        "type": "string",
                        "description": "Tracking number such as PP-2026-0002.",
                    }
                },
                "required": ["tracking_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_parcel_history",
            "description": "Get the full delivery history (list of timestamped events) of one fictional ParcelPilot parcel by its tracking number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {
                        "type": "string",
                        "description": "Tracking number such as PP-2026-0002.",
                    }
                },
                "required": ["tracking_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_parcels",
            "description": "Search the fictional demonstration database by tracking number, recipient name, origin, destination, current location, or status (for example 'Karachi', 'Ayesha', or 'Delayed').",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search text: a name, city, status, or tracking number.",
                    }
                },
                "required": ["query"],
            },
        },
    },
]

GEMINI_FUNCTION_DECLARATIONS: list[dict] = [
    {
        "name": tool["function"]["name"],
        "description": tool["function"]["description"],
        "parameters": tool["function"]["parameters"],
    }
    for tool in TOOL_DEFINITIONS
]

# The allow-list. execute_tool() will only ever call these four functions,
# no matter what a model asks for.
_TOOL_FUNCTIONS = {
    "get_parcel_status": get_parcel_status,
    "get_delivery_estimate": get_delivery_estimate,
    "get_parcel_history": get_parcel_history,
    "search_parcels": search_parcels,
}


def execute_tool(name: object, arguments: object) -> dict:
    """Validate and run one model-requested tool call.

    Returns a JSON-serialisable dict. Unknown function names, non-dict
    arguments and crashing tools all become readable error dicts, so a
    malformed model response can never crash the chat loop or run
    arbitrary code.
    """
    if not isinstance(name, str) or name not in _TOOL_FUNCTIONS:
        return {
            "ok": False,
            "error": "unknown_tool",
            "message": f"Unknown tool '{name}'. Only the four ParcelPilot tools may be used.",
        }
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return {
            "ok": False,
            "error": "invalid_arguments",
            "message": f"Tool '{name}' received invalid arguments: expected an object, got {type(arguments).__name__}.",
        }
    try:
        if name == "search_parcels":
            return search_parcels(arguments.get("query", ""))
        return _TOOL_FUNCTIONS[name](arguments.get("tracking_number", ""))
    except Exception as exc:  # pragma: no cover - defensive safety net
        return {
            "ok": False,
            "error": "tool_execution_failed",
            "message": f"Tool '{name}' failed unexpectedly ({type(exc).__name__}).",
        }
