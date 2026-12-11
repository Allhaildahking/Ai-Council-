"""Validated, durable approval operations backed by Neon Data API.

Approval tokens are random capabilities; only SHA-256 hashes are persisted.
All reads and decisions are scoped by Neon-verified user JWT + RLS.
Approvals record intent only. They do not execute external actions.
"""
from __future__ import annotations

import hashlib
import json
import secrets
from typing import Any

import httpx

from app.tool_registry import validate_tool_arguments

MAX_PARAMETER_BYTES = 16_384
ACTION_TOOL_IDS = {
    "github.branch.create": "github.branch.create",
    "github.pull_request.create": "github.pull_request.create",
    "github.pull_request.merge": "github.pull_request.merge",
    "youtube.video.upload": "youtube.video.upload",
    "youtube.video.publish": "youtube.video.publish",
    "youtube.thumbnail.set": "youtube.thumbnail.set",
    "youtube.playlist.add": "youtube.playlist.add",
    "deployment.production": "deployment.production",
    "trading.order.submit": "trading.order.submit",
}
WRITE_ACTIONS = set(ACTION_TOOL_IDS)


class ApprovalError(ValueError):
    pass


class ApprovalStorageError(RuntimeError):
    pass


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _public(row: dict[str, Any], *, token: str | None = None) -> dict[str, Any]:
    result = {
        "approval_id": str(row["id"]),
        "action": row["action"],
        "tool_id": row["tool_id"],
        "target": row["target"],
        "parameters": row["parameters"],
        "estimated_cost": row["estimated_cost"],
        "requested_by": "authenticated-user",
        "status": row["status"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "decision_at": row.get("decision_at"),
    }
    if token is not None:
        result["approval_token"] = token
    return result


class NeonApprovalStore:
    def _validate(
        self, *, action: str, tool_id: str, target: str, parameters: dict[str, Any]
    ) -> None:
        if action not in WRITE_ACTIONS:
            raise ApprovalError("This action is not in the approval allowlist.")
        if ACTION_TOOL_IDS.get(action) != tool_id:
            raise ApprovalError("The tool ID does not match the requested action.")
        if not target.strip():
            raise ApprovalError("An exact action target is required.")
        try:
            validate_tool_arguments(tool_id, parameters)
        except ValueError as exc:
            raise ApprovalError(str(exc)) from exc
        if len(json.dumps(parameters, ensure_ascii=False).encode("utf-8")) > MAX_PARAMETER_BYTES:
            raise ApprovalError("Approval parameters exceed the 16 KB limit.")

    @staticmethod
    def _headers(authorization: str) -> dict[str, str]:
        return {
            "Authorization": authorization,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def create(
        self, *, data_api_url: str, authorization: str, user_id: str,
        action: str, tool_id: str, target: str, parameters: dict[str, Any],
        estimated_cost: str = "unknown",
    ) -> dict[str, Any]:
        self._validate(action=action, tool_id=tool_id, target=target, parameters=parameters)
        token = secrets.token_urlsafe(32)
        token_hash = _token_hash(token)
        request_body = {
            "action": action,
            "tool_id": tool_id,
            "target": target,
            "parameters": parameters,
            "estimated_cost": estimated_cost[:120],
        }
        request_hash = hashlib.sha256(
            json.dumps(request_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        payload = {
            **request_body,
            "user_id": user_id,
            "request_hash": request_hash,
            "idempotency_key": secrets.token_urlsafe(24),
            "capability_token_hash": token_hash,
        }
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
                response = await client.post(
                    f"{data_api_url.rstrip('/')}/action_approvals",
                    params={"select": "id,action,tool_id,target,parameters,estimated_cost,status,created_at,expires_at,decision_at"},
                    headers={**self._headers(authorization), "Prefer": "return=representation"},
                    json=payload,
                )
            if response.status_code not in (200, 201):
                raise ApprovalStorageError("Unable to persist approval in Neon.")
            rows = response.json()
            if not isinstance(rows, list) or len(rows) != 1:
                raise ApprovalStorageError("Neon returned an invalid approval response.")
            return _public(rows[0], token=token)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ApprovalStorageError("Neon approval storage returned an invalid response.") from exc

    async def get(
        self, *, data_api_url: str, authorization: str, approval_id: str,
        token: str, user_id: str,
    ) -> dict[str, Any]:
        if len(token) > 160:
            raise ApprovalError("Approval not found or invalid approval token.")
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
                response = await client.get(
                    f"{data_api_url.rstrip('/')}/action_approvals",
                    params={
                        "id": f"eq.{approval_id}",
                        "select": "id,user_id,action,tool_id,target,parameters,estimated_cost,status,created_at,expires_at,decision_at,capability_token_hash",
                        "limit": "1",
                    },
                    headers=self._headers(authorization),
                )
            if response.status_code != 200:
                raise ApprovalStorageError("Unable to load approval from Neon.")
            rows = response.json()
            if not isinstance(rows, list) or len(rows) != 1:
                raise ApprovalError("Approval not found or invalid approval token.")
            row = rows[0]
            if row["user_id"] != user_id or not secrets.compare_digest(
                row["capability_token_hash"], _token_hash(token)
            ):
                raise ApprovalError("Approval not found or invalid approval token.")
            return _public(row)
        except ApprovalError:
            raise
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ApprovalStorageError("Neon approval storage returned an invalid response.") from exc

    async def decide(
        self, *, data_api_url: str, authorization: str, approval_id: str,
        token: str, decision: str, user_id: str,
    ) -> dict[str, Any]:
        if decision not in {"approved", "rejected"}:
            raise ApprovalError("Decision must be approved or rejected.")
        if len(token) > 160:
            raise ApprovalError("Approval not found, expired, or already decided.")
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
                response = await client.post(
                    f"{data_api_url.rstrip('/')}/rpc/decide_action_approval",
                    headers=self._headers(authorization),
                    json={
                        "p_approval_id": approval_id,
                        "p_decision": decision,
                        "p_token_hash": _token_hash(token),
                    },
                )
            if response.status_code != 200:
                raise ApprovalStorageError("Unable to record approval decision.")
            rows = response.json()
            if not isinstance(rows, list) or len(rows) != 1:
                raise ApprovalError("Approval not found, expired, or already decided.")
            row = rows[0]
            if row["user_id"] != user_id:
                raise ApprovalError("Approval not found, expired, or already decided.")
            return _public(row)
        except ApprovalError:
            raise
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ApprovalStorageError("Neon approval storage returned an invalid response.") from exc


approval_store = NeonApprovalStore()
