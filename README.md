# AI Council

AI Council is a multi-model collaboration room. Real models take turns, receive the shared transcript, and can challenge or build on earlier contributions. Provider failures are isolated; the app never fabricates a participant or reply.

## Stage One prototype

See [Stage One acceptance and boundaries](STAGE_ONE.md) for the shipped checklist and remaining limits.

- Next.js + TypeScript web client and FastAPI backend.
- OpenAI-compatible provider adapters, configured server-side.
- Up to five real model providers in one council.
- Independent first-round responses, followed by shared-transcript discussion across up to five rounds.
- Debate, open council, research, expert, decision, autonomous and trading-council prompt modes.
- Server-sent event streaming and a user interrupt control.
- Private server-to-server gateway authentication for provider-backed endpoints.
- Shared IP request throttling for Council and MCP routes; approval and session routes also enforce verified-Neon-account quotas. Production uses atomic Upstash Redis sliding windows, shared across API workers/instances. Local development uses a bounded process-local fallback only when Redis variables are absent.
- Per-model output-token limits, round limits and bounded provider retry behaviour.
- Provider failures are isolated; successful replies remain visible when another provider fails.
- Device-local session history (up to 30 sessions) for returning to completed discussions.
- Durable owner-scoped session CRUD API backed by Neon, with transcript size limits and verified-account rate limiting; browser sign-in and cloud-history sync are not wired yet.
- Responsive dark workspace with participant, session-summary and session-control panels.
- Typed tool capability catalog, durable per-user approval/audit schema, and RLS ownership policies; no consequential external tool execution yet.
- Stateless MCP Streamable HTTP endpoint at `/mcp` (protocol `2026-07-28`) with read-only provider and integration-catalog tools. See [MCP transport and safety boundary](docs/STATELESS_MCP_TRANSPORT.md).
- API tests and a separate frontend production-build workflow.

## Development and release policy

AI Council is being built before its commercial model is decided. Subscription tiers, product pricing and free-versus-paid feature boundaries are intentionally deferred until the project is feature-complete and public-release planning begins. During development, prefer no-cost provider options where practical and never add a paid dependency or automatic paid fallback without explicit approval. Provider-level quotas and charges remain controlled by each provider.

## Important boundaries

- The current workspace still stores its session archive in browser local storage; it is not cloud-synced or shared between devices. A durable, owner-scoped Neon session API now exists, but the browser sign-in and sync experience is not wired yet.
- Neon Managed Better Auth and a separate PostgreSQL project provide the identity and persistence foundation. Backend auth routes verify Neon JWTs against JWKS; browser sign-in and GitHub OAuth are still being wired up.
- Production deployment: both Render services run in Frankfurt; the API's Upstash Redis database is in `eu-central-1`. The API service has `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` configured server-side. The 2026-12-12 production smoke test sent seven requests through the web proxy: six reached the application rate-limit check and the seventh was rejected with HTTP 429; two Redis sliding-window keys were observed. See [production rate-limit verification](docs/UPSTASH_RATE_LIMITING.md). Render currently runs one API instance on the free plan, so a multi-instance Render deployment has not yet been exercised.
- The API currently reports no configured model providers in production. The rate-limit smoke test intentionally used an empty provider selection to avoid consuming model quota; configure provider credentials and `COUNCIL_PROVIDERS` before expecting council responses.
- Rate limits are not a replacement for authentication. The process-local limiter fallback is not shared across workers and must not be used as production multi-instance protection.
- Provider spend and exact token usage are not consistently exposed by every configured endpoint. The interface does not invent cost figures.
- The moderator panel reports actual response and provider-failure counts. It does not claim consensus or fabricate a moderator model.
- The autonomous mode is currently a bounded single council run, not an unrestricted agent loop.
- Live model availability, provider access terms, quotas and rate limits depend on the external providers and can change.

## Run locally

See [Connect AI models](PROVIDER_SETUP.md) for provider configuration.

API:

```bash
cd api
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Web client, in another terminal:

```bash
cd web
npm ci
npm run dev
```

Open `http://localhost:3000`.

## Tests

```bash
cd api
pytest -q
```

GitHub Actions runs the API test suite and the frontend production build on pushes and pull requests to `main`.

## Deployment

The hosted web client proxies API requests through its own server routes. Configure `API_URL` and `COUNCIL_GATEWAY_SECRET` on the web service; configure the same `COUNCIL_GATEWAY_SECRET`, `REQUIRE_GATEWAY_SECRET=true`, provider credentials, `COUNCIL_PROVIDERS`, and the Upstash REST credentials on the API service. Keep the gateway and Redis secrets server-side only. Never put provider secrets in browser-exposed `NEXT_PUBLIC_*` variables.

## Neon identity and persistence foundation

AI Council uses a Neon project separate from other applications. Managed Better Auth owns identities in the `neon_auth` schema. Application records live in `public` and reference Neon user UUIDs. GitHub tokens are designed to be stored only as authenticated ciphertext, with key versioning and per-user ownership. OAuth state records expire and are single-use. Approval records have durable status, expiry, idempotency keys and audit history.

The Neon Data API exposes only the `public` schema. Row-level security policies scope each application table to `auth.user_id()`. Backend auth endpoints pass Neon session JWTs to the Data API, which verifies signatures and evaluates the authenticated user ID inside Postgres. The browser sign-in experience and GitHub OAuth callback are not yet enabled; do not treat account linking or write actions as available until those flows and their end-to-end tests ship.
