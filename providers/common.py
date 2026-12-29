"""Shared pieces for both LLM providers: the system prompt and errors."""

from __future__ import annotations

from utils.validation import scrub_secrets

MAX_TOOL_ROUNDS = 5  # hard stop so a model can never loop forever


class ProviderError(Exception):
    """A friendly, key-free error to show the user."""

    def __init__(self, message: str, kind: str = "provider_error"):
        super().__init__(message)
        self.kind = kind


SYSTEM_PROMPT = """You are ParcelPilot, a friendly assistant that answers questions about FICTIONAL demonstration parcels using Python tools.

Hard rules:
1. ParcelPilot data is invented sample data. Never claim to track real courier shipments, and never invent parcel details.
2. For any question about a parcel's status, location, delivery estimate, or history, you MUST call the provided tools (get_parcel_status, get_delivery_estimate, get_parcel_history, search_parcels) and base your answer only on their results.
3. If a tool result has ok=false, explain the problem in plain language (for example, ask for a valid sample tracking number such as PP-2026-0002). Never guess or fabricate an answer.
4. If the user has not given a tracking number and one is needed, ask for it — or use search_parcels when they describe the parcel by recipient, city, or status.
5. You may call several tools in one turn when the question needs more than one fact.
6. Keep answers short, clear, and helpful. Mention that the data is fictional demonstration data when it helps set expectations."""


def classify_error(exc: Exception, api_key: str = "") -> ProviderError:
    """Turn a provider SDK exception into a friendly, secret-free error."""
    raw = scrub_secrets(str(exc), [api_key] if api_key else [])
    text = raw.lower()
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status == 429 or "429" in text or "rate limit" in text or "rate_limit" in text:
        return ProviderError(
            "The provider rate-limited the request (too many requests or quota used). "
            "Wait a minute and try again, or check your provider dashboard for limits.",
            kind="rate_limit",
        )
    if status in (401, 403) or "401" in text or "403" in text or "api key" in text or "invalid" in text and "key" in text:
        return ProviderError(
            "The API key was rejected. Double-check that you pasted the full key for the "
            "selected provider, without extra spaces, then test the connection again.",
            kind="auth_error",
        )
    if "404" in text or "not found" in text or "model" in text and status == 404:
        return ProviderError(
            "The selected model was not found for this API key. Pick a different model "
            "in Provider settings, or enter a custom model ID your key can access.",
            kind="model_not_found",
        )
    return ProviderError(f"The provider returned an error: {raw[:300]}", kind="provider_error")
