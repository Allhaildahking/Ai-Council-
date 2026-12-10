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
| `OPENROUTER_API_KEY` | OpenRouter |

## 2. Configure the four hosted seats

Set `COUNCIL_PROVIDERS` to this JSON array. The Cloudflare URL uses the supported `${CLOUDFLARE_ACCOUNT_ID}` environment placeholder; the API expands it at startup. Seat-local fallback chains can be listed in `COUNCIL_FALLBACKS`, a JSON object keyed by the exact seat IDs, but automatic model switching is disabled by default.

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
    "id": "openrouter-muse-ember",
    "name": "Muse Ember 1.1 via OpenRouter",
    "base_url": "https://openrouter.ai/api/v1",
    "api_key_env": "OPENROUTER_API_KEY",
    "model": "meta/muse-ember-1.1:free"
  }
]
```

Gemini's older 2.5 Flash model ID is no longer the preferred current choice; this configuration uses Flash-Lite. Verify model availability and quotas in each provider dashboard. Provider access and rate limits can change. A configured seat is not considered healthy until a live request succeeds.

Cloudflare Workers AI's OpenAI-compatible endpoint is `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1`. The API token must have Workers AI permissions. The separate AI Gateway `/ai/run` example is a different request format and is not used by this adapter.

Example `COUNCIL_FALLBACKS` value (only use models confirmed for your own provider account). It has no effect unless `COUNCIL_ALLOW_MODEL_FALLBACKS=true` is explicitly set on the API service:

```json
{
  "gemini-flash-lite": ["gemini-3.5-flash-lite"],
  "cloudflare-llama": ["@cf/zai-org/glm-4.7-flash", "@cf/nvidia/nemotron-3-120b-a12b"],
  "openrouter-muse-ember": ["openrouter/free"]
}
```

Automatic model fallback is disabled by default for every seat. Enabling it is an explicit operator decision and should happen only after checking each fallback model, provider billing terms, account quota and regional availability. OpenRouter requests also disable provider-level routing fallbacks, preventing the gateway from silently selecting another provider route.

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
- Each seat can define an ordered `fallback_models` array, but the API ignores all configured fallback models unless `COUNCIL_ALLOW_MODEL_FALLBACKS=true` is explicitly set. When enabled, it tries them only after availability failures (404, 410, 429, 5xx, or transport/timeouts); authentication and request-validation errors do not trigger fallbacks. Review the cost and quota terms of every fallback before enabling this switch.
- Each successful message includes `served_model` and `used_fallback` metadata so the UI/API can identify the model that actually answered. Fallbacks remain within that seat and use its configured provider endpoint and credentials.
- Configure fallback model IDs only after confirming they are supported by that provider and account. A model fallback does not protect against a full provider outage; that requires a separate provider route.
- Stop button aborts the active request.
- No configured providers means the session endpoint returns HTTP 503; no fake output is generated.
- Up to 30 completed or interrupted sessions are saved in the current browser. Export JSON or Markdown before clearing local history.
- Participants can be muted and assigned roles; active/role preferences are saved locally. BYOK supports Groq, Google AI Studio, OpenRouter and Cloudflare Workers AI. Browser-to-local Ollama is not implemented in the hosted build.

## Security, quotas and limitations

- Hosted provider keys remain in API environment variables. Optional BYOK keys entered in Participants stay in browser memory for the current tab and are sent to the API over HTTPS only with Council requests; they are not written to localStorage or the session-history store. They are still processed by the hosted API, so only enter keys if you trust the service and remove the BYOK seat when finished.
- Never put provider or gateway secrets in `NEXT_PUBLIC_*` variables.
- Do not commit `.env` files.
- Provider quotas, access terms and any charges vary by model, account and region; review provider dashboards before use. AI Council product pricing and subscription tiers are deferred until public-release planning.
- The prototype supports up to five active providers total (hosted plus BYOK), a five-round limit and per-model request bounds. Exact provider spend is not available consistently, so billing enforcement and dollar-denominated estimates are not provided.
- Session history is local to the browser. Participant active/role preferences are also local. There is no user account, cloud sync or shared project workspace yet.
- BYOK currently supports Groq, Google AI Studio, OpenRouter and Cloudflare Workers AI. BYOK keys are held in tab memory, sent to the API over HTTPS with requests, and never persisted in localStorage. Browser-to-local Ollama is not available in the hosted build because the hosted API cannot reach the user’s device localhost.
