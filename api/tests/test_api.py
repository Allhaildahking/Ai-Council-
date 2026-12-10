import json

import pytest
from fastapi.testclient import TestClient

from app import main


def test_health_endpoint():
    client = TestClient(main.app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_capabilities_reports_configured_models(monkeypatch):
    monkeypatch.setattr(main, "configured_providers", lambda: [
        {"id": "alpha", "name": "Alpha", "model": "alpha-v1"}
    ])
    response = TestClient(main.app).get("/api/v1/capabilities")
    assert response.status_code == 200
    assert response.json()["live_models_configured"] is True
    assert response.json()["providers"][0]["name"] == "Alpha"


def test_council_requires_provider_configuration(monkeypatch):
    monkeypatch.setattr(main, "configured_providers", lambda: [])
    response = TestClient(main.app).post(
        "/api/v1/council",
        json={"prompt": "Evaluate this plan", "mode": "roundtable", "rounds": 1},
    )
    assert response.status_code == 503


def test_council_streams_real_orchestrator_events(monkeypatch):
    monkeypatch.setattr(main, "configured_providers", lambda: [
        {"id": "alpha", "name": "Alpha", "model": "alpha-v1"}
    ])

    async def fake_run_council(**kwargs):
        yield {"type": "session_started", "models": ["Alpha"]}
        yield {"type": "message", "model_name": "Alpha", "content": "A real test fixture."}
        yield {"type": "session_finished"}

    monkeypatch.setattr(main, "run_council", fake_run_council)
    response = TestClient(main.app).post(
        "/api/v1/council",
        json={"prompt": "Test", "mode": "roundtable", "rounds": 1},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert '"type": "message"' in response.text
    assert "A real test fixture." in response.text



def test_council_enforces_five_provider_limit(monkeypatch):
    observed = {}

    monkeypatch.setattr(main, "configured_providers", lambda: [
        {"id": str(index), "name": f"Model {index}", "model": f"model-{index}"}
        for index in range(8)
    ])

    async def fake_run_council(**kwargs):
        observed["provider_count"] = len(kwargs["providers"])
        yield {"type": "session_started", "models": [p["name"] for p in kwargs["providers"]]}
        yield {"type": "session_finished"}

    monkeypatch.setattr(main, "run_council", fake_run_council)
    response = TestClient(main.app).post(
        "/api/v1/council",
        json={"prompt": "Test provider cap", "mode": "open_council", "rounds": 1},
    )
    assert response.status_code == 200
    assert observed["provider_count"] == 5
