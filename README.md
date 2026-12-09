# AI Council

AI Council is a multi-model group chat. Different models take turns responding to the same question, read earlier contributions, and challenge or build on one another.

## Current prototype

- Next.js + TypeScript web client
- FastAPI backend
- Multiple OpenAI-compatible inference providers
- Shared transcript passed from one model to the next
- Roundtable, debate and synthesis modes
- Streaming server-sent events
- Per-session round and output-token limits
- Provider failures are isolated; users can stop a session
- No simulated model replies

## Run locally

See [Connect AI models](PROVIDER_SETUP.md) for provider configuration and full instructions.

Quick start:

```bash
cd api
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`.

## Tests

```bash
cd api
pytest -q
```

GitHub Actions runs the API test suite on pushes and pull requests to `main`.

## Important limitations

This is an early prototype, not a finished hosted product. It does not yet include durable chat history, user authentication, project workspaces, OAuth integrations, or a production deployment. Live model availability depends on the provider credentials and quotas configured by the operator. Free tiers can change.
