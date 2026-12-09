# Connect AI models

AI Council currently supports providers exposing an OpenAI-compatible `/chat/completions` endpoint. You can connect multiple providers and multiple models. The council calls each configured model in turn; every later model receives the earlier replies in the shared transcript.

## 1. Add provider credentials

Copy `api/.env.example` to `api/.env` and add your own keys. Keep this file private and out of Git.

Set `COUNCIL_PROVIDERS` to a JSON array. Example:

```json
[
  {
    "id": "groq-llama",
    "name": "Llama via Groq",
    "base_url": "https://api.groq.com/openai/v1",
    "api_key_env": "GROQ_API_KEY",
    "model": "llama-3.3-70b-versatile"
  },
  {
    "id": "openrouter-muse-ember",
    "name": "Muse Ember 1.1 via OpenRouter",
    "base_url": "https://openrouter.ai/api/v1",
    "api_key_env": "OPENROUTER_API_KEY",
    "model": "meta/muse-ember-1.1:free"
  },
  {
    "id": "openrouter-flint",
    "name": "Flint 1.1 via OpenRouter",
    "base_url": "https://openrouter.ai/api/v1",
    "api_key_env": "OPENROUTER_API_KEY",
    "model": "recursive/flint-v1.1:free"
  }
]
```

The example model IDs are illustrative; confirm current availability and free-tier eligibility in each provider's dashboard. Free access is quota-limited and may change. A provider key does not guarantee that every model is free.

## 2. Run the API

```bash
cd api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

On Windows, activate with `.venv\\Scripts\\activate`.

## 3. Run the web app

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`. The API address can be overridden with `NEXT_PUBLIC_API_URL`.

## Session behaviour

- Roundtable, debate and synthesis modes.
- 1–3 rounds; each round calls every configured model sequentially.
- Later models receive the full conversation so far.
- One provider failure does not stop the remaining members.
- Stop button aborts the active request.
- No configured providers means the session endpoint returns HTTP 503; no fake output is generated.

## Security and cost

- Keep provider keys on the API server only.
- Do not commit `.env` files.
- Provider calls can incur charges depending on the account, model, and quota. Review provider pricing before enabling a model.
- The prototype has strict round and per-response token caps, but does not yet provide durable session history, user accounts, or billing enforcement.
