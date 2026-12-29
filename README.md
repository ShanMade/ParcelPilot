# ParcelPilot

**Live demo:** https://parcel-pilot.streamlit.app/

An AI-powered parcel tracking assistant built with Python and Streamlit.
Ask questions in natural language — *"Where is PP-2026-0002?"*, *"Which
parcels are delayed?"* — and the assistant answers by **calling real Python
functions** (LLM tool calling) that look the parcel up in a sample database.
Answers come from the data, never from guessing.

> **Important:** All parcel data in ParcelPilot is **fictional demonstration
> data** created for learning. The app does not track real shipments from
> any courier, and tracking numbers in the format `PP-YYYY-NNNN` will not
> exist anywhere else.

ParcelPilot is **BYOK (bring your own key)**: you connect your own Google
Gemini or Groq API key in the app. Nothing is hardcoded, stored in the repo,
or saved into chat history.

![ParcelPilot screenshot](docs/screenshot.png)

<!-- Screenshot placeholder: run the app locally, ask about PP-2026-0004,
     and save a screenshot to docs/screenshot.png -->

## Features

- Clean, responsive Streamlit chat UI (mobile / tablet / desktop), light
  theme by default with an optional dark-theme toggle
- Genuine **tool calling** with both Google Gemini (`google-genai`) and
  Groq (`groq`) official SDKs — multiple tool calls per turn supported
- Four Python tools: `get_parcel_status`, `get_delivery_estimate`,
  `get_parcel_history`, `search_parcels`
- Parcel result cards with status colour, progress bar, route, estimate,
  current location, and expandable delivery history
- Suggested questions, clickable sample parcels, copy-response button,
  clear / new conversation, loading states, friendly error messages
- BYOK provider settings: password-masked key input, provider and model
  selection, custom model ID, connection test, disconnect
- Hardened loop: allow-listed tools only (the model can never run arbitrary
  code), argument validation, malformed-response handling, a hard cap on
  tool rounds (no infinite loops), and API keys scrubbed from every error

## Technology stack

- Python 3.12+ (also runs on 3.11)
- [Streamlit](https://streamlit.io) for the UI
- [Google Gemini API](https://ai.google.dev) via the official `google-genai` SDK
- [Groq API](https://console.groq.com) via the official `groq` SDK
- Plain Python dictionaries/JSON for the fictional sample database
- `pytest` for automated tests

## Project structure

```
ParcelPilot/
  app.py                  # Streamlit interface + chat flow
  requirements.txt
  .env.example            # template for optional local/deployment keys
  .gitignore
  README.md
  .streamlit/
    config.toml           # light theme + server settings
  data/
    __init__.py
    parcels.py            # 8 fictional parcels (plain dictionaries)
  tools/
    __init__.py
    parcel_tools.py       # the 4 Python tools + tool definitions + dispatcher
  providers/
    __init__.py
    common.py             # shared system prompt + friendly error mapping
    gemini.py             # Gemini tool-calling loop
    groq.py               # Groq tool-calling loop
  utils/
    __init__.py
    validation.py         # tracking-number validation + secret scrubbing
  tests/
    test_tools.py         # tool/validation tests
    test_providers.py     # tool-calling loop tests with fake SDK clients
```

## Sample parcel dataset

Eight fictional parcels covering every lifecycle status:

| Tracking # | Recipient | Route | Status |
|---|---|---|---|
| PP-2026-0001 | Ayesha Khan | Karachi → Lahore | Delivered |
| PP-2026-0002 | Bilal Ahmed | Islamabad → Karachi | In transit |
| PP-2026-0003 | Chen Wei | Shenzhen → Singapore | Delayed |
| PP-2026-0004 | Fatima Noor | Dubai → Karachi | Out for delivery |
| PP-2026-0005 | Diego Ramírez | Madrid → Lisbon | Delivery attempted |
| PP-2026-0006 | Emma Johnson | Toronto → New York | Processing |
| PP-2026-0007 | Hassan Ali | Faisalabad → Quetta | Dispatched |
| PP-2026-0008 | Priya Sharma | Mumbai → Delhi | Order received |

Statuses: Order received · Processing · Dispatched · In transit ·
Out for delivery · Delivered · Delayed · Delivery attempted.

Each record is a Python dictionary with tracking number, recipient, origin,
destination, status, current location, estimated delivery date, last-updated
timestamp, and a timestamped delivery history.

## How LLM tool calling works (beginner-friendly)

Think of the AI model as a smart receptionist who can *talk* but cannot look
anything up. ParcelPilot gives that receptionist four tools — ordinary Python
functions — and a rule book:

1. **You ask a question.** *"When will PP-2026-0004 be delivered?"*
2. **ParcelPilot forwards your question to the model**, together with a
   description of each tool: its name, what it does, and what arguments it
   needs (`get_delivery_estimate(tracking_number)`).
3. **The model replies with a request, not an answer** — something like
   *"please run `get_delivery_estimate` with `tracking_number="PP-2026-0004"`"*.
   This is called a **tool call**. The model never runs code itself.
4. **ParcelPilot validates the request** (is this tool on the allow-list? are
   the arguments well-formed?), then **runs the matching Python function**
   against the sample database.
5. **The real result is sent back to the model**, which now writes the final
   human-friendly answer using only that data.
6. If the model asks for more tools (comparing two parcels, say), the loop
   repeats — up to a hard cap, so it can never spin forever.

Because the model can only *request* the four registered functions, and every
request is validated in `tools/parcel_tools.py`, a hallucinating or manipulated
model still cannot execute arbitrary code or invent parcel facts: if a tool
fails, the assistant says so and asks for a valid sample tracking number.

Gemini and Groq express tool calls in slightly different formats
(function-call parts vs. tool-call messages), so `providers/gemini.py` and
`providers/groq.py` each contain a small translation layer around the same
core loop in `tools/parcel_tools.py`.

## BYOK configuration

You need your own API key from one of:

- **Gemini:** [Google AI Studio](https://aistudio.google.com/apikey)
- **Groq:** [Groq Cloud console](https://console.groq.com/keys)

In the app, open **Provider settings** in the sidebar: choose the provider,
paste your key (password-masked), pick a model (or enter a custom model ID),
and press **Test connection**. The key lives only in Streamlit session state
for that browser session — it is never committed, logged, written to chat
history, or shown in error messages (errors are scrubbed before display).
**Disconnect** clears it immediately.

For deployments you may instead provide the key as an app secret /
environment variable (`GEMINI_API_KEY` / `GROQ_API_KEY` — see
`.env.example`); the app pre-fills from those when present but still treats
the in-app field as the source of truth.

> Data-handling note: your key is sent directly to the provider you pick,
> and your chat text is processed under that provider's terms and data
> policy. This is a demonstration app over fictional data — never enter
> real personal or shipment information.

## Local installation

```bash
git clone https://github.com/<your-username>/ParcelPilot.git
cd ParcelPilot
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the application

```bash
streamlit run app.py
```

Then open the URL Streamlit prints (usually http://localhost:8501), paste
your Gemini or Groq key in **Provider settings**, test the connection, and
ask about a sample parcel.

Run the tests (no API keys needed — provider loops are tested with fake
SDK clients):

```bash
pip install pytest
pytest -q
```

## GitHub repository setup

```bash
git init
git add .
git commit -m "Build ParcelPilot"
git branch -M main
git remote add origin https://github.com/<your-username>/ParcelPilot.git
git push -u origin main
```

The `.gitignore` already excludes `.env` and `.streamlit/secrets.toml`, so
keys can never be committed accidentally. Double-check with
`git status` before pushing.

## Streamlit Community Cloud deployment

1. Push the project to GitHub (above).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with
   GitHub.
3. Click **New app**, pick your repository/branch, and set the main file
   path to `app.py`.
4. (Optional) In **Advanced settings → Secrets**, add
   `GEMINI_API_KEY = "..."` and/or `GROQ_API_KEY = "..."` so users only
   need to pick a provider/model. Never commit these values to the repo.
5. Deploy. Users bring their own keys in Provider settings if you did not
   configure secrets.

## Limitations

- Demonstration database only: 8 fictional parcels, no real courier APIs.
- `search_parcels` uses simple substring matching (right-sized for 8 records).
- Live provider calls depend on the user's key, quota, and model access;
  the automated tests exercise the tool-calling loops with fake clients,
  not live APIs.
- Conversation history lives in the current session only (by design — keys
  and chats are never persisted server-side by this app).
- One provider/model per conversation; no streaming responses.

## Future improvements

- Real (or mock-carrier) parcel API integration behind the same four tools
- Streaming answers and richer comparison views for multiple parcels
- Persistent, encrypted per-user preferences
- Multi-language UI, map visualisation of routes, email/SMS notifications
- Broader automated coverage, including optional live-API smoke tests
