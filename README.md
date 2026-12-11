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
- Best-effort shared in-process throttle of six council starts per minute and 30 per hour.
- Per-model output-token limits, round limits and bounded provider retry behaviour.
- Provider failures are isolated; successful replies remain visible when another provider fails.
- Device-local session history (up to 30 sessions) for returning to completed discussions.
- Responsive dark workspace with participant, session-summary and session-control panels.
- Typed tool capability catalog and short-lived approval-record foundation; no consequential external tool execution or durable approvals yet.
- Stateless MCP Streamable HTTP endpoint at `/mcp` (protocol `2026-07-28`) with read-only provider/catalog inspection and public GitHub repository reads. See [MCP transport and safety boundary](docs/STATELESS_MCP_TRANSPORT.md) and [GitHub public read adapter](docs/GITHUB_PUBLIC_READ.md).
- API tests and a separate frontend production-build workflow.

## Development and release policy

AI Council is being built before its commercial model is decided. Subscription tiers, product pricing and free-versus-paid feature boundaries are intentionally deferred until the project is feature-complete and public-release planning begins. During development, prefer no-cost provider options where practical and never add a paid dependency or automatic paid fallback without explicit approval. Provider-level quotas and charges remain controlled by each provider.

## Important boundaries

- Session history is stored in the current browser's local storage. It is not cloud-synced, shared between devices, or protected by user authentication.
- No PostgreSQL/database-backed workspace, accounts, project memory, or OAuth integrations are included in this prototype.
- The request throttle is process-local and shared by visitors; it is not a durable per-user quota or a replacement for authentication.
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

The hosted web client proxies API requests through its own server routes. Configure `API_URL` and `COUNCIL_GATEWAY_SECRET` on the web service; configure the same `COUNCIL_GATEWAY_SECRET`, `REQUIRE_GATEWAY_SECRET=true`, provider credentials and `COUNCIL_PROVIDERS` on the API service. Keep the gateway secret server-side only. Never put provider secrets in browser-exposed `NEXT_PUBLIC_*` variables.
