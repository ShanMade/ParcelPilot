"""ParcelPilot — an AI-powered parcel tracking assistant (fictional data).

Run locally with:

    streamlit run app.py

ParcelPilot uses *your own* Gemini or Groq API key (BYOK). The key lives
only in Streamlit session state (or your deployment's secrets) and is
never stored in chat history, logs, or error messages. All parcel data is
fictional demonstration data — this app does not track real shipments.
"""

from __future__ import annotations

import os

import streamlit as st

from data.parcels import PARCELS, STATUS_PROGRESS
from providers import gemini as gemini_provider
from providers import groq as groq_provider
from providers.common import ProviderError
from utils.validation import scrub_secrets

st.set_page_config(page_title="ParcelPilot", page_icon="📦", layout="wide")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SUGGESTED_QUESTIONS = [
    "Where is parcel PP-2026-0002 right now?",
    "When will PP-2026-0004 be delivered?",
    "Show me the delivery history for PP-2026-0003",
    "Which parcels are delayed?",
    "Find parcels for Ayesha Khan",
    "Compare the status of PP-2026-0001 and PP-2026-0005",
]

STATUS_COLORS = {
    "Delivered": "#1a7f37",
    "Out for delivery": "#1f6feb",
    "In transit": "#8250df",
    "Delayed": "#cf222e",
    "Delivery attempted": "#bc4c00",
    "Dispatched": "#0969da",
    "Processing": "#57606a",
    "Order received": "#57606a",
}

DARK_CSS = """
<style>
[data-testid="stAppViewContainer"] { background-color: #0d1117; color: #e6edf3; }
[data-testid="stHeader"] { background-color: #0d1117; }
[data-testid="stSidebar"] { background-color: #161b22; }
[data-testid="stSidebar"] * { color: #e6edf3 !important; }
[data-testid="stChatInput"] { background-color: #161b22; }
[data-testid="stChatMessage"] { background-color: rgba(255,255,255,0.04); }
input, textarea, select { background-color: #161b22 !important; color: #e6edf3 !important; }
</style>
"""


# ---------------------------------------------------------------------------
# Session state + secrets helpers
# ---------------------------------------------------------------------------


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("messages", [])  # [{role, content, cards}]
    ss.setdefault("provider", "Gemini")
    ss.setdefault("dark_theme", False)
    ss.setdefault("pending_prompt", None)
    ss.setdefault("model_choice_gemini", gemini_provider.DEFAULT_MODEL)
    ss.setdefault("model_choice_groq", groq_provider.DEFAULT_MODEL)
    ss.setdefault("custom_model_gemini", "")
    ss.setdefault("custom_model_groq", "")
    ss.setdefault("gemini_api_key", "")
    ss.setdefault("groq_api_key", "")


def _secret_or_env(name: str) -> str:
    """Deployment secret (Streamlit secrets) or local environment variable."""
    try:
        value = st.secrets.get(name, None)  # type: ignore[attr-defined]
        if value:
            return str(value)
    except Exception:
        pass
    return os.environ.get(name, "")


def _active_key() -> str:
    if st.session_state.provider == "Gemini":
        return st.session_state.get("gemini_api_key", "") or _secret_or_env("GEMINI_API_KEY")
    return st.session_state.get("groq_api_key", "") or _secret_or_env("GROQ_API_KEY")


def _active_model() -> str:
    provider = st.session_state.provider
    suffix = "gemini" if provider == "Gemini" else "groq"
    choice = st.session_state.get(f"model_choice_{suffix}", "")
    if choice == "__custom__":
        return st.session_state.get(f"custom_model_{suffix}", "").strip()
    return choice


def _clear_conversation() -> None:
    st.session_state.messages = []
    st.session_state.pending_prompt = None


# ---------------------------------------------------------------------------
# Parcel card rendering
# ---------------------------------------------------------------------------


def _parcel_from_number(tracking_number: str) -> dict | None:
    for parcel in PARCELS:
        if parcel["tracking_number"] == tracking_number:
            return parcel
    return None


def _cards_from_tool_results(tool_results: list[dict]) -> list[dict]:
    """Collect full parcel records mentioned by successful tool results."""
    seen: list[str] = []
    for entry in tool_results:
        result = entry.get("result") or {}
        if not result.get("ok"):
            continue
        numbers = []
        if result.get("tracking_number"):
            numbers.append(result["tracking_number"])
        for item in result.get("results", []) or []:
            if isinstance(item, dict) and item.get("tracking_number"):
                numbers.append(item["tracking_number"])
        for number in numbers:
            if number not in seen:
                seen.append(number)
    cards = [_parcel_from_number(n) for n in seen]
    return [c for c in cards if c]


def render_parcel_card(parcel: dict) -> None:
    status = parcel["status"]
    color = STATUS_COLORS.get(status, "#57606a")
    progress = STATUS_PROGRESS.get(status, 0)
    with st.container(border=True):
        top_left, top_right = st.columns([3, 2])
        with top_left:
            st.markdown(f"**`{parcel['tracking_number']}`** · {parcel['recipient_name']}")
            st.markdown(
                f'<span style="color:{color};font-weight:600;">● {status}</span>',
                unsafe_allow_html=True,
            )
        with top_right:
            st.markdown(
                f"<div style='text-align:right;color:#57606a;font-size:0.85em;'>"
                f"Updated {str(parcel['last_updated'])[:16].replace('T', ' ')}</div>",
                unsafe_allow_html=True,
            )
        st.progress(progress / 100, text=f"{progress}% on its way")
        route_left, route_right = st.columns(2)
        with route_left:
            st.markdown(f"**From:** {parcel['origin']}")
            st.markdown(f"**To:** {parcel['destination']}")
        with route_right:
            st.markdown(f"**Current location:** {parcel['current_location']}")
            st.markdown(f"**Estimated delivery:** {parcel['estimated_delivery_date']}")
        with st.expander("Delivery history"):
            for event in parcel["history"]:
                st.markdown(
                    f"- `{str(event['timestamp'])[:16].replace('T', ' ')}` — "
                    f"**{event['event']}** ({event['location']})"
                )


# ---------------------------------------------------------------------------
# Chat turn processing (the tool-calling loop lives in providers/)
# ---------------------------------------------------------------------------


def process_prompt(prompt: str) -> None:
    ss = st.session_state
    ss.messages.append({"role": "user", "content": prompt})
    history = [{"role": m["role"], "content": m["content"]} for m in ss.messages]

    provider_name = ss.provider
    api_key = _active_key()
    model = _active_model()

    if not api_key:
        ss.messages.append(
            {
                "role": "assistant",
                "content": (
                    "I can help once an API key is connected. Open **Provider settings** "
                    "in the sidebar, paste your own "
                    f"{provider_name} API key (bring-your-own-key), test the connection, "
                    "and ask again. Keys stay in this browser session and are never saved "
                    "to the conversation."
                ),
                "cards": [],
            }
        )
        return
    if not model:
        ss.messages.append(
            {
                "role": "assistant",
                "content": (
                    "No model is selected. Pick a model in **Provider settings**, or enter "
                    "a custom model ID, then try again."
                ),
                "cards": [],
            }
        )
        return

    provider_module = gemini_provider if provider_name == "Gemini" else groq_provider
    try:
        with st.spinner("Asking the model — it may call the parcel tools…"):
            reply = provider_module.chat(api_key=api_key, model=model, history=history)
    except ProviderError as exc:
        ss.messages.append(
            {
                "role": "assistant",
                "content": f"⚠️ {scrub_secrets(str(exc), [api_key])}",
                "cards": [],
            }
        )
        return
    except Exception as exc:  # never surface raw SDK errors (keys, internals)
        ss.messages.append(
            {
                "role": "assistant",
                "content": (
                    "⚠️ Something went wrong contacting the provider. "
                    f"{scrub_secrets(str(exc), [api_key])[:200]} "
                    "Check your key and model in Provider settings, then try again."
                ),
                "cards": [],
            }
        )
        return

    text = reply.get("text") or "I could not produce an answer for that. Please try rephrasing."
    ss.messages.append(
        {
            "role": "assistant",
            "content": text,
            "cards": _cards_from_tool_results(reply.get("tool_results", [])),
        }
    )


# ---------------------------------------------------------------------------
# Sidebar: provider settings (BYOK) + sample data
# ---------------------------------------------------------------------------


def render_sidebar() -> None:
    ss = st.session_state
    with st.sidebar:
        st.header("Provider settings")
        st.caption(
            "Bring your own key. Keys are kept only in this session "
            "(or your deployment secrets) and are never written to chat "
            "history, logs, or files."
        )

        provider = st.radio(
            "AI provider",
            ["Gemini", "Groq"],
            index=0 if ss.provider == "Gemini" else 1,
            horizontal=True,
            key="provider_radio",
        )
        ss.provider = provider
        suffix = "gemini" if provider == "Gemini" else "groq"
        module = gemini_provider if provider == "Gemini" else groq_provider
        secret_name = "GEMINI_API_KEY" if provider == "Gemini" else "GROQ_API_KEY"

        current_key = ss.get(f"{suffix}_api_key", "") or _secret_or_env(secret_name)
        entered_key = st.text_input(
            f"{provider} API key",
            value=current_key,
            type="password",
            key=f"{suffix}_api_key_input",
            placeholder=("Uses deployment secret" if current_key else "Paste your API key"),
            help=(
                "Password-masked. Stored only in session state for this "
                "browser session. On Streamlit Community Cloud you can "
                "instead set this as an app secret — the app will pick it up."
            ),
        )
        ss[f"{suffix}_api_key"] = entered_key

        choice = st.selectbox(
            "Model",
            list(module.SUGGESTED_MODELS) + ["__custom__"],
            format_func=lambda v: "Custom model ID…" if v == "__custom__" else v,
            key=f"model_choice_{suffix}",
        )
        if choice == "__custom__":
            st.text_input(
                "Custom model ID",
                key=f"custom_model_{suffix}",
                placeholder="e.g. gemini-2.5-flash-lite",
            )

        col_test, col_disconnect = st.columns(2)
        with col_test:
            if st.button("Test connection", use_container_width=True):
                model = _active_model()
                if not _active_key():
                    st.error("Add an API key first.")
                elif not model:
                    st.error("Enter a model ID first.")
                else:
                    with st.spinner("Testing…"):
                        ok, message = module.test_connection(_active_key(), model)
                    (st.success if ok else st.error)(message)
        with col_disconnect:
            if st.button("Disconnect", use_container_width=True):
                ss[f"{suffix}_api_key"] = ""
                st.rerun()

        st.divider()
        ss.dark_theme = st.toggle("Dark theme", value=ss.dark_theme)
        st.divider()

        st.subheader("Sample parcels")
        st.caption(
            "Fictional demonstration data — ParcelPilot does not track "
            "real courier shipments. Tap one to ask about it:"
        )
        for parcel in PARCELS:
            if st.button(
                f"{parcel['tracking_number']} — {parcel['status']}",
                key=f"sample_{parcel['tracking_number']}",
                use_container_width=True,
            ):
                ss.pending_prompt = f"Where is parcel {parcel['tracking_number']} right now?"
                st.rerun()

        st.divider()
        st.caption(
            "Note: your key is sent directly to the provider you choose "
            "(Google or Groq). Your chat text and tool results are handled "
            "under that provider's own data policy — never send real "
            "personal or tracking data into this demonstration app."
        )


# ---------------------------------------------------------------------------
# Main workspace
# ---------------------------------------------------------------------------


def render_message(message: dict, index: int) -> None:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        for parcel in message.get("cards", []):
            render_parcel_card(parcel)
        if message["role"] == "assistant":
            with st.expander("Copy response"):
                # Streamlit code blocks include a built-in copy button.
                st.code(message["content"], language=None)


def main() -> None:
    init_state()
    ss = st.session_state

    if ss.dark_theme:
        st.markdown(DARK_CSS, unsafe_allow_html=True)

    render_sidebar()

    # Header
    head_left, head_right = st.columns([4, 1])
    with head_left:
        st.title("📦 ParcelPilot")
        st.caption(
            "AI parcel-tracking assistant over **fictional demonstration data** — "
            "it cannot look up real courier shipments."
        )
    with head_right:
        st.write("")
        if st.button("New conversation", use_container_width=True):
            _clear_conversation()
            st.rerun()

    # Welcome + suggestions when the conversation is empty
    if not ss.messages:
        st.markdown(
            "Ask about a sample parcel in plain language — for example "
            "*“When will PP-2026-0004 arrive?”* The assistant uses real Python "
            "tools behind the scenes to look the parcel up, so answers come "
            "from the database, never from guessing."
        )
        st.markdown("**Try one of these:**")
        cols = st.columns(2)
        for i, question in enumerate(SUGGESTED_QUESTIONS):
            if cols[i % 2].button(question, key=f"suggestion_{i}", use_container_width=True):
                ss.pending_prompt = question
                st.rerun()

    # A pending prompt (suggestion or sidebar sample) runs before rendering.
    if ss.pending_prompt:
        prompt = ss.pending_prompt
        ss.pending_prompt = None
        process_prompt(prompt)
        st.rerun()

    # Conversation history
    for i, message in enumerate(ss.messages):
        render_message(message, i)

    # Input
    if prompt := st.chat_input("Ask about a parcel… e.g. “Where is PP-2026-0002?”"):
        process_prompt(prompt)
        st.rerun()

    if ss.messages and st.button("Clear conversation"):
        _clear_conversation()
        st.rerun()


if __name__ == "__main__":
    main()
