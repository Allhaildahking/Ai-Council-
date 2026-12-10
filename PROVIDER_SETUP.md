# Connect AI models

AI Council supports providers exposing an OpenAI-compatible `/chat/completions` endpoint. Configure multiple providers. First-round replies are independent; from round two onward, each model receives the shared transcript, including earlier members' replies.

## 1. Add provider credentials

Copy `api/.env.example` to `api/.env` and add your own keys. Keep this file private and out of Git.

Set `COUNCIL_PROVIDERS` to a JSON array. Example:

```json
[
  {
    "id": "groq-oss",
    "name": "GPT OSS 20B via Groq",
    "base_url": "https://api.groq.com/openai/v1",
    "api_key_env": "GROQ_API_KEY",
    "model": "openai/gpt-oss-20b"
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

The example model IDs are illustrative; confirm current availability and free-tier eligibility in each provider's dashboard. Free access is quota-limited and may change. A provider key does not guarantee that every model is free. The council uses at most five configured providers. If a legacy Gemma entry is still present in `COUNCIL_PROVIDERS`, the API exposes that seat as **OpenRouter Free Router** (`openrouter/free`), which dynamically selects an eligible free chat model rather than claiming a fixed model identity.

## 2. Run the API

```bash
cd api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

On Windows, activate with `.venv\\Scripts\\activate`.

For local development, leave `REQUIRE_GATEWAY_SECRET=false` in the API environment. If you set a gateway secret locally, the web server must use the same value.

## 3. Run the web app

In `web/.env.local`, set the API server URL:

```bash
API_URL=http://localhost:8000
```

Then run:

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`.

## Session behaviour

- Debate, open council, research, expert, decision, autonomous and trading-council modes.
- Up to five rounds; each round calls every configured model sequentially.
- Later models receive the shared conversation so far.
- One provider failure does not stop the remaining members.
- Transient 429 and 5xx responses receive bounded retries.
- Stop button aborts the active request.
- No configured providers means the session endpoint returns HTTP 503; no fake output is generated.
- Up to 30 completed or interrupted sessions are saved in the current browser.

## Security and cost

- Keep provider keys on the API server only.
- In the hosted deployment, set the same high-entropy `COUNCIL_GATEWAY_SECRET` on the API and web services, and set `REQUIRE_GATEWAY_SECRET=true` on the API. The web service sends the secret only from server-side routes.
- Never put provider or gateway secrets in `NEXT_PUBLIC_*` variables.
- Do not commit `.env` files.
- Provider calls can incur charges depending on the account, model and quota. Review provider pricing before enabling a model.
- The prototype enforces a five-provider limit, a five-round limit and per-model request bounds. Exact provider spend is not available consistently, so billing enforcement and dollar-denominated estimates are not provided.
- Session history is local to the browser. There is no user account, cloud sync or shared project workspace yet.
