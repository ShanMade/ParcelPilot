"""Small validation helpers shared by the tools and the providers.

Keeping validation in one place means the four parcel tools, the LLM
tool-call dispatcher, and the UI all agree on what a tracking number
looks like and how errors should be reported.
"""

from __future__ import annotations

import re

# ParcelPilot tracking numbers look like PP-2026-0001. We accept input with
# or without hyphens/spaces ("pp20260001") and normalise it before lookup.
_TRACKING_RE = re.compile(r"^PP\d{8}$")


def normalize_tracking_number(value: object) -> str | None:
    """Return the canonical tracking number, or None if the input is invalid.

    "pp-2026-0001", "PP 2026 0001" and "PP20260001" all normalise to
    "PP-2026-0001". Anything else returns None.
    """
    if not isinstance(value, str):
        return None
    compact = re.sub(r"[\s\-]+", "", value).upper()
    if not _TRACKING_RE.match(compact):
        return None
    return f"{compact[:2]}-{compact[2:6]}-{compact[6:]}"


def is_valid_tracking_number(value: object) -> bool:
    return normalize_tracking_number(value) is not None


def validate_tracking_number(value: object) -> dict:
    """Validate a tool argument, returning a structured result dict.

    Used by the tool dispatcher so malformed model output becomes a
    readable error the model can relay to the user — never an exception
    that crashes the loop.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return {
            "ok": False,
            "error": "missing_tracking_number",
            "message": "No tracking number was provided. Please ask for a tracking number such as PP-2026-0002.",
        }
    normalized = normalize_tracking_number(value)
    if normalized is None:
        return {
            "ok": False,
            "error": "invalid_tracking_number",
            "message": f"'{value}' does not look like a ParcelPilot tracking number (format PP-YYYY-NNNN).",
        }
    return {"ok": True, "tracking_number": normalized}


def scrub_secrets(text: str, secrets_to_hide: list[str] | None = None) -> str:
    """Remove anything that looks like an API key from an error message.

    Provider exceptions sometimes echo request details. Before an error is
    shown in the UI or written to a log, run it through here to make sure a
    key can never leak accidentally.
    """
    cleaned = text or ""
    for secret in secrets_to_hide or []:
        if secret:
            cleaned = cleaned.replace(secret, "[redacted]")
    # Catch common key shapes even if we were not told about them.
    cleaned = re.sub(r"(AIza[0-9A-Za-z_\-]{20,})", "[redacted]", cleaned)
    cleaned = re.sub(r"(gsk_[0-9A-Za-z]{20,})", "[redacted]", cleaned)
    cleaned = re.sub(r"(sk-[0-9A-Za-z_\-]{20,})", "[redacted]", cleaned)
    return cleaned
