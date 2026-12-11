"""Short-lived, process-local approval records.

This is a safe workflow primitive, not a durable multi-user approval service.
No external action is executed by approving a record.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from copy import deepcopy
import secrets
import threading
from typing import Any

from app.tool_registry import validate_tool_arguments

APPROVAL_TTL_SECONDS = 15 * 60
MAX_PARAMETER_BYTES = 16_384
MAX_RECORDS = 500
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
WRITE_ACTIONS = {
    "github.branch.create",
    "github.pull_request.create",
    "github.pull_request.merge",
    "youtube.video.upload",
    "youtube.video.publish",
    "youtube.thumbnail.set",
    "youtube.playlist.add",
    "deployment.production",
    "trading.order.submit",
}


class ApprovalError(ValueError):
    pass


class ApprovalStore:
    def __init__(self) -> None:
        self._records: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create(
        self,
        *,
        user_id: str = "local-test",
        action: str,
        tool_id: str,
        target: str,
        parameters: dict[str, Any],
        estimated_cost: str = "unknown",
        requested_by: str = "unverified-client",
    ) -> dict[str, Any]:
        if action not in WRITE_ACTIONS:
            raise ApprovalError("This action is not in the approval allowlist.")
        if ACTION_TOOL_IDS.get(action) != tool_id:
            raise ApprovalError("The tool ID does not match the requested action.")
        if not tool_id.strip() or not target.strip():
            raise ApprovalError("A tool ID and exact action target are required.")
        try:
            validate_tool_arguments(tool_id, parameters)
        except ValueError as exc:
            raise ApprovalError(str(exc)) from exc
        if len(str(parameters).encode("utf-8")) > MAX_PARAMETER_BYTES:
            raise ApprovalError("Approval parameters exceed the 16 KB limit.")
        now = datetime.now(timezone.utc)
        approval_id = secrets.token_urlsafe(18)
        token = secrets.token_urlsafe(32)
        record = {
            "approval_id": approval_id,
            "user_id": user_id,
            "token": token,
            "action": action,
            "tool_id": tool_id,
            "target": target,
            "parameters": deepcopy(parameters),
            "estimated_cost": estimated_cost[:120],
            "requested_by": requested_by[:120],
            "status": "pending",
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=APPROVAL_TTL_SECONDS)).isoformat(),
            "decision_at": None,
        }
        with self._lock:
            for existing in self._records.values():
                self._expire(existing)
            expired = [key for key, value in self._records.items() if value["status"] == "expired"]
            for key in expired:
                self._records.pop(key, None)
            while len(self._records) >= MAX_RECORDS:
                oldest = next(iter(self._records))
                self._records.pop(oldest, None)
            self._records[approval_id] = record
        return self._public(record, include_token=True)

    def decide(self, approval_id: str, token: str, decision: str, *, user_id: str = "local-test") -> dict[str, Any]:
        if decision not in {"approved", "rejected"}:
            raise ApprovalError("Decision must be approved or rejected.")
        with self._lock:
            record = self._records.get(approval_id)
            if not record or record["user_id"] != user_id or not secrets.compare_digest(record["token"], token):
                raise ApprovalError("Approval not found or invalid approval token.")
            self._expire(record)
            if record["status"] != "pending":
                raise ApprovalError(f"Approval is already {record['status']}.")
            record["status"] = decision
            record["decision_at"] = datetime.now(timezone.utc).isoformat()
            return self._public(record)

    def get(self, approval_id: str, token: str, *, user_id: str) -> dict[str, Any]:
        with self._lock:
            record = self._records.get(approval_id)
            if not record or not secrets.compare_digest(record["token"], token):
                raise ApprovalError("Approval not found or invalid approval token.")
            self._expire(record)
            return self._public(record)

    @staticmethod
    def _expire(record: dict[str, Any]) -> None:
        if record["status"] != "pending":
            return
        if datetime.now(timezone.utc) >= datetime.fromisoformat(record["expires_at"]):
            record["status"] = "expired"

    @staticmethod
    def _public(record: dict[str, Any], include_token: bool = False) -> dict[str, Any]:
        fields = (
            "approval_id", "action", "tool_id", "target", "parameters",
            "estimated_cost", "requested_by", "status", "created_at",
            "expires_at", "decision_at",
        )
        result = {key: deepcopy(record[key]) for key in fields}
        if include_token:
            result["approval_token"] = record["token"]
        return result


approval_store = ApprovalStore()
