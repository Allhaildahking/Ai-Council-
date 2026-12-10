"""Capability manifest for the first AI Council tool-gateway milestone.

Entries are intentionally descriptive only. A tool is not executable until an adapter,
authentication flow, consent scope, and runtime are implemented and tested.
"""
from typing import Any

TOOL_MANIFEST: list[dict[str, Any]] = [
    {
        "id": "github.repository.read",
        "provider": "github",
        "auth_type": "oauth",
        "permissions": ["repository:read"],
        "cost_class": "byok_or_connected_account",
        "data_types": ["repository_metadata", "source_code"],
        "execution_environment": "hosted_api",
        "idempotency": "read_only",
        "timeout_seconds": 20,
        "approval": "user_authorization",
        "status": "planned",
        "enabled": False,
    },
    {
        "id": "github.pull_request.create",
        "provider": "github",
        "auth_type": "oauth",
        "permissions": ["pull_requests:write", "contents:write"],
        "cost_class": "byok_or_connected_account",
        "data_types": ["repository_metadata", "source_code", "pull_request"],
        "execution_environment": "hosted_api",
        "idempotency": "idempotency_key_required",
        "timeout_seconds": 30,
        "approval": "explicit_per_action",
        "status": "planned",
        "enabled": False,
    },
    {
        "id": "youtube.video.upload",
        "provider": "youtube",
        "auth_type": "oauth_pkce",
        "permissions": ["youtube.upload"],
        "cost_class": "quota_limited",
        "data_types": ["video", "metadata"],
        "execution_environment": "browser_or_user_controlled_worker",
        "idempotency": "upload_id_required",
        "timeout_seconds": 900,
        "approval": "explicit_per_action",
        "status": "planned",
        "enabled": False,
    },
    {
        "id": "local.python.execute",
        "provider": "pyodide",
        "auth_type": "none",
        "permissions": ["sandbox:execute"],
        "cost_class": "local_browser_compute",
        "data_types": ["user_supplied_code", "analysis_output"],
        "execution_environment": "browser",
        "idempotency": "execution_id",
        "timeout_seconds": 60,
        "approval": "workspace_consent",
        "status": "planned",
        "enabled": False,
    },
]


def list_tools() -> list[dict[str, Any]]:
    """Return copies so callers cannot mutate the process-wide manifest."""
    return [dict(item, permissions=list(item["permissions"]), data_types=list(item["data_types"])) for item in TOOL_MANIFEST]
