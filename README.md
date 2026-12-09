# AI Council

A multi-model AI room where independent assistants discuss a shared question, challenge one another, and produce a reasoned synthesis.

## Status
Early prototype scaffold. Real provider integrations and model-to-model orchestration are the next build steps.

## Architecture
- `web/`: Next.js + TypeScript client
- `api/`: FastAPI service and orchestration layer
- One canonical transcript shared across providers
- Server-controlled turn limits, timeouts, and budgets

## Local development

### API
```bash
cd api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Web
```bash
cd web
npm install
npm run dev
```

The interface can run without provider credentials. Add provider keys to the API environment to enable real model responses. Never commit secrets.
