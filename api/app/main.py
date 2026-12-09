from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="AI Council API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "ai-council-api"}

@app.get("/api/v1/capabilities")
async def capabilities():
    # Report only configured providers; never fabricate model availability.
    return {"modes": ["roundtable", "debate", "synthesis"], "providers": [], "live_models_configured": False}
