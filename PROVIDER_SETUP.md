# Connect AI models

AI Council accepts providers exposing an OpenAI-compatible `/chat/completions` endpoint. The current hosted lineup is designed to use independent inference services rather than routing most seats through one gateway.

## 1. Configure credentials

Add provider credentials to the API service environment. Never commit keys or paste them into source control.

| Environment variable | Provider |
|---|---|
| `GROQ_API_KEY` | Groq |
| `GEMINI_API_KEY` | Google AI Studio |
| `CLOUDFLARE_API_TOKEN` | Cloudflare Workers AI |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account identifier |
| `SAMBANOVA_API_KEY` | SambaNova Cloud |
| `OPENROUTER_API_KEY` | OpenRouter (optional fifth-seat fallback) |

## 2. Configure the five seats

Set `COUNCIL_PROVIDERS` to this JSON array. The Cloudflare URL uses the supported `${CLOUDFLARE_ACCOUNT_ID}` environment placeholder; the API expands it at startup. Optional seat-local fallback chains can be configured separately in `COUNCIL_FALLBACKS`, a JSON object keyed by the exact seat IDs.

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
    "id": "gemini-flash-lite",
    "name": "Gemini 3.1 Flash-Lite",
    "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "api_key_env": "GEMINI_API_KEY",
    "model": "gemini-3.1-flash-lite"
  },
  {
    "id": "cloudflare-llama",
    "name": "Llama 3.1 8B via Cloudflare",
    "base_url": "https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID}/ai/v1",
    "api_key_env": "CLOUDFLARE_API_TOKEN",
    "model": "@cf/meta/llama-3.1-8b-instruct-fast",
    "fallback_models": ["@cf/zai-org/glm-4.7-flash", "@cf/nvidia/nemotron-3-120b-a12b"]
  },
  {
    "id": "sambanova-glm",
    "name": "GPT OSS 120B via SambaNova",
    "base_url": "https://api.sambanova.ai/v1",
    "api_key_env": "SAMBANOVA_API_KEY",
    "model": "gpt-oss-120b"
  },
  {
    "id": "openrouter-muse-ember",
    "name": "Muse Ember 1.1 via OpenRouter",
    "base_url": "https://openrouter.ai/api/v1",
    "api_key_env": "OPENROUTER_API_KEY",
    "model": "meta/muse-ember-1.1:free"
  }
]
```

Gemini's older 2.5 Flash model ID is no longer the preferred current choice; this configuration uses Flash-Lite. Verify model availability and quotas in each provider dashboard. Free access is rate-limited and can change. A configured seat is not considered healthy until a live request succeeds.

Cloudflare Workers AI's OpenAI-compatible endpoint is `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1`. The API token must have Workers AI permissions. The separate AI Gateway `/ai/run` example is a different request format and is not used by this adapter.

Example `COUNCIL_FALLBACKS` value (only use models confirmed for your own provider account):

```json
{
  "gemini-flash-lite": ["gemini-3.5-flash-lite"],
  "cloudflare-llama": ["@cf/zai-org/glm-4.7-flash", "@cf/nvidia/nemotron-3-120b-a12b"],
  "openrouter-muse-ember": ["openrouter/free"]
}
```

The Groq and SambaNova seats are deliberately left without automatic model fallbacks until a zero-cost alternative is verified for those accounts. This avoids silently routing requests to a paid model.

## 3. Run the API locally

```bash
cd api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

On Windows, activate with `.venv\\Scripts\\activate`.

For local development, leave `REQUIRE_GATEWAY_SECRET=false` in the API environment. If you set a gateway secret locally, the web server must use the same value.

## 4. Run the web app

In `web/.env.local`, set:

```env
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
- Each seat can define its own ordered `fallback_models` array. The API tries those models only after availability failures (404, 410, 429, 5xx, or transport/timeouts); authentication and request-validation errors do not trigger fallbacks.
- Each successful message includes `served_model` and `used_fallback` metadata so the UI/API can identify the model that actually answered. Fallbacks remain within that seat and use its configured provider endpoint and credentials.
- Configure fallback model IDs only after confirming they are supported by that provider and account. A model fallback does not protect against a full provider outage; that requires a separate provider route.
- Stop button aborts the active request.
- No configured providers means the session endpoint returns HTTP 503; no fake output is generated.
- Up to 30 completed or interrupted sessions are saved in the current browser.

## Security, quotas and limitations

- Keep provider keys on the API server only.
- Never put provider or gateway secrets in `NEXT_PUBLIC_*` variables.
- Do not commit `.env` files.
- Free-tier limits vary by provider, model, account and region; review dashboards before use.
- The prototype enforces a five-provider limit, a five-round limit and per-model request bounds. Exact provider spend is not available consistently, so billing enforcement and dollar-denominated estimates are not provided.
- Session history is local to the browser. There is no user account, cloud sync or shared project workspace yet.
