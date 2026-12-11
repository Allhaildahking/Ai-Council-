import asyncio
import json

import httpx
import pytest

from app import approvals


def test_neon_approval_round_trip_persists_only_token_hash(monkeypatch):
    real_async_client = httpx.AsyncClient
    state = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-neon-session"
        if request.method == "POST" and request.url.path.endswith("/action_approvals"):
            payload = json.loads(request.content)
            state["payload"] = payload
            state["row"] = {
                "id": "00000000-0000-0000-0000-000000000001",
                "user_id": "00000000-0000-0000-0000-000000000002",
                "action": payload["action"],
                "tool_id": payload["tool_id"],
                "target": payload["target"],
                "parameters": payload["parameters"],
                "estimated_cost": payload["estimated_cost"],
                "status": "pending",
                "created_at": "2026-12-11T20:00:00Z",
                "expires_at": "2026-12-11T20:15:00Z",
                "decision_at": None,
                "capability_token_hash": payload["capability_token_hash"],
            }
            return httpx.Response(201, json=[{k: v for k, v in state["row"].items() if k != "capability_token_hash"}])
        if request.method == "GET" and request.url.path.endswith("/action_approvals"):
            return httpx.Response(200, json=[state["row"]])
        if request.method == "POST" and request.url.path.endswith("/rpc/decide_action_approval"):
            payload = json.loads(request.content)
            assert payload["p_token_hash"] == state["payload"]["capability_token_hash"]
            assert payload["p_decision"] == "approved"
            row = {**state["row"], "status": "approved", "decision_at": "2026-12-11T20:01:00Z"}
            return httpx.Response(200, json=[row])
        return httpx.Response(404, json={"message": "not found"})

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        approvals.httpx,
        "AsyncClient",
        lambda **kwargs: real_async_client(transport=transport, **kwargs),
    )

    async def exercise():
        store = approvals.NeonApprovalStore()
        created = await store.create(
            data_api_url="https://data.example.test/rest/v1",
            authorization="Bearer test-neon-session",
            user_id="00000000-0000-0000-0000-000000000002",
            action="github.pull_request.create",
            tool_id="github.pull_request.create",
            target="owner/repo",
            parameters={"head": "topic", "base": "main", "title": "Security test"},
            estimated_cost="unknown",
        )
        assert created["status"] == "pending"
        assert created["approval_token"]
        assert "capability_token_hash" not in created
        assert state["payload"]["capability_token_hash"] != created["approval_token"]
        assert len(state["payload"]["capability_token_hash"]) == 64

        with pytest.raises(approvals.ApprovalError):
            await store.get(
                data_api_url="https://data.example.test/rest/v1",
                authorization="Bearer test-neon-session",
                approval_id=created["approval_id"],
                token=created["approval_token"],
                user_id="00000000-0000-0000-0000-000000000099",
            )

        verified = await store.get(
            data_api_url="https://data.example.test/rest/v1",
            authorization="Bearer test-neon-session",
            approval_id=created["approval_id"],
            token=created["approval_token"],
            user_id="00000000-0000-0000-0000-000000000002",
        )
        assert verified["status"] == "pending"

        decided = await store.decide(
            data_api_url="https://data.example.test/rest/v1",
            authorization="Bearer test-neon-session",
            approval_id=created["approval_id"],
            token=created["approval_token"],
            decision="approved",
            user_id="00000000-0000-0000-0000-000000000002",
        )
        assert decided["status"] == "approved"
        assert "approval_token" not in decided

    asyncio.run(exercise())
