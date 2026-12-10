import json
import os
import secrets

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.orchestrator import run_council
from app.providers import configured_providers

app = FastAPI(title="AI Council API", version="0.3.1")
origins = [item.strip() for item in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

COUNCIL_MODES = ["debate", "open_council", "research", "expert", "decision", "autonomous", "trading_council"]


def require_gateway(request: Request):
    expected = os.getenv("COUNCIL_GATEWAY_SECRET", "").strip()
    required = os.getenv("REQUIRE_GATEWAY_SECRET", "false").lower() == "true"
    supplied = request.headers.get("x-council-gateway-key", "")
    if not expected:
        if required:
            raise HTTPException(status_code=503, detail="Council gateway authentication is not configured.")
        return
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Invalid gateway credentials.")

class CouncilRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)
    # roundtable and synthesis remain accepted for backwards compatibility.
    mode: str = Field(default="open_council", pattern="^(debate|open_council|research|expert|decision|autonomous|trading_council|roundtable|synthesis)$")
    rounds: int = Field(default=1, ge=1, le=5)
    max_tokens_per_model: int = Field(default=420, ge=64, le=1200)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "ai-council-api"}

@app.get("/api/v1/capabilities")
async def capabilities(_: None = Depends(require_gateway)):
    providers = configured_providers()[:5]
    return {
        "modes": COUNCIL_MODES,
        "providers": [{"id": p["id"], "name": p["name"], "model": p["model"]} for p in providers],
        "live_models_configured": len(providers) > 0,
    }

@app.post("/api/v1/council")
async def council(request: CouncilRequest, _: None = Depends(require_gateway)):
    providers = configured_providers()[:5]
    if not providers:
        raise HTTPException(status_code=503, detail="No providers configured. Add COUNCIL_PROVIDERS and the referenced API keys.")
    async def events():
        async for event in run_council(
            prompt=request.prompt,
            mode=request.mode,
            rounds=request.rounds,
            max_tokens=request.max_tokens_per_model,
            providers=providers,
        ):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache, no-transform",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    })
