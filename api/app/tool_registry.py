"""Typed tool contracts for the AI Council integration gateway.

Schemas are validation contracts only. Every adapter remains disabled until its
credential flow, execution boundary, and end-to-end tests are implemented.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import re
from typing import Any


def _schema(properties: dict[str, dict[str, Any]], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def _string(description: str, *, maximum: int = 500, enum: list[str] | None = None, pattern: str | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "string", "description": description, "minLength": 1, "maxLength": maximum}
    if enum:
        value["enum"] = enum
    if pattern:
        value["pattern"] = pattern
    return value


def _integer(description: str, minimum: int = 1, maximum: int = 2_147_483_647) -> dict[str, Any]:
    return {"type": "integer", "description": description, "minimum": minimum, "maximum": maximum}


TOOL_MANIFEST: list[dict[str, Any]] = [
    {
        "id": "github.repository.read", "provider": "github", "auth_type": "github_app_installation",
        "permissions": ["metadata:read", "contents:read"], "cost_class": "byok_or_connected_account",
        "data_types": ["repository_metadata", "source_code"], "execution_environment": "hosted_api",
        "idempotency": "read_only", "timeout_seconds": 20, "approval": "user_authorization",
        "status": "planned", "enabled": False,
        "description": "Read metadata and selected files from an explicitly connected GitHub repository.",
        "input_schema": _schema({
            "owner": _string("GitHub owner or organization.", maximum=100),
            "repository": _string("Repository name.", maximum=100),
            "path": _string("Optional repository-relative file path.", maximum=500),
            "ref": _string("Optional branch, tag, or commit.", maximum=200),
        }, ["owner", "repository"]),
    },
    {
        "id": "github.pull_request.create", "provider": "github", "auth_type": "oauth",
        "permissions": ["pull_requests:write", "contents:write"], "cost_class": "byok_or_connected_account",
        "data_types": ["repository_metadata", "source_code", "pull_request"], "execution_environment": "hosted_api",
        "idempotency": "idempotency_key_required", "timeout_seconds": 30, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Create a pull request in the specified repository after explicit approval.",
        "input_schema": _schema({
            "head": _string("Source branch.", maximum=200),
            "base": _string("Target branch.", maximum=200),
            "title": _string("Pull request title.", maximum=256),
            "body": {"type": "string", "description": "Pull request description.", "maxLength": 20_000},
            "draft": {"type": "boolean", "description": "Create as a draft pull request."},
        }, ["head", "base", "title"]),
    },
    {
        "id": "github.branch.create", "provider": "github", "auth_type": "oauth",
        "permissions": ["contents:write"], "cost_class": "byok_or_connected_account",
        "data_types": ["repository_metadata", "source_code", "branch"], "execution_environment": "hosted_api",
        "idempotency": "idempotency_key_required", "timeout_seconds": 30, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Create a branch from an explicit base ref after approval.",
        "input_schema": _schema({
            "branch": _string("New branch name.", maximum=200),
            "base": _string("Existing branch, tag, or commit SHA.", maximum=200),
        }, ["branch", "base"]),
    },
    {
        "id": "github.pull_request.merge", "provider": "github", "auth_type": "oauth",
        "permissions": ["pull_requests:write"], "cost_class": "byok_or_connected_account",
        "data_types": ["repository_metadata", "pull_request"], "execution_environment": "hosted_api",
        "idempotency": "idempotency_key_required", "timeout_seconds": 30, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Merge one identified pull request after explicit approval.",
        "input_schema": _schema({
            "pull_number": _integer("Pull request number."),
            "merge_method": _string("GitHub merge method.", maximum=20, enum=["merge", "squash", "rebase"]),
        }, ["pull_number", "merge_method"]),
    },
    {
        "id": "youtube.video.upload", "provider": "youtube", "auth_type": "oauth_pkce",
        "permissions": ["youtube.upload"], "cost_class": "quota_limited",
        "data_types": ["video", "metadata"], "execution_environment": "browser_or_user_controlled_worker",
        "idempotency": "upload_id_required", "timeout_seconds": 900, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Upload a selected video file with reviewed metadata; publishing is a separate action.",
        "input_schema": _schema({
            "file_ref": _string("User-selected local or connected-storage file reference.", maximum=1000),
            "title": _string("Video title.", maximum=100),
            "description": {"type": "string", "description": "Video description.", "maxLength": 5000},
            "privacy_status": _string("Uploaded videos remain private until a separate publish approval.", maximum=20, enum=["private"]),
            "category_id": _string("Optional YouTube category ID.", maximum=10),
            "tags": {"type": "array", "description": "Optional video tags.", "items": {"type": "string", "maxLength": 100}, "maxItems": 30},
        }, ["file_ref", "title", "privacy_status"]),
    },
    {
        "id": "youtube.video.publish", "provider": "youtube", "auth_type": "oauth_pkce",
        "permissions": ["youtube.force-ssl"], "cost_class": "quota_limited",
        "data_types": ["video", "metadata"], "execution_environment": "browser_or_user_controlled_worker",
        "idempotency": "video_id_required", "timeout_seconds": 120, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Change an uploaded video's visibility after showing the exact video and destination state.",
        "input_schema": _schema({
            "video_id": _string("YouTube video ID.", maximum=64),
            "privacy_status": _string("Requested visibility.", maximum=20, enum=["public", "unlisted", "private"]),
        }, ["video_id", "privacy_status"]),
    },
    {
        "id": "youtube.thumbnail.set", "provider": "youtube", "auth_type": "oauth_pkce",
        "permissions": ["youtube.upload"], "cost_class": "quota_limited",
        "data_types": ["video", "thumbnail"], "execution_environment": "browser_or_user_controlled_worker",
        "idempotency": "video_id_required", "timeout_seconds": 60, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Set the thumbnail for one identified YouTube video after approval.",
        "input_schema": _schema({
            "video_id": _string("YouTube video ID.", maximum=64),
            "image_ref": _string("User-selected thumbnail file reference.", maximum=1000),
        }, ["video_id", "image_ref"]),
    },
    {
        "id": "youtube.playlist.add", "provider": "youtube", "auth_type": "oauth_pkce",
        "permissions": ["youtube"], "cost_class": "quota_limited",
        "data_types": ["video", "playlist"], "execution_environment": "hosted_api",
        "idempotency": "playlist_video_pair", "timeout_seconds": 60, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Add one identified video to one identified playlist after approval.",
        "input_schema": _schema({
            "playlist_id": _string("Destination playlist ID.", maximum=128),
            "video_id": _string("Video ID to add.", maximum=64),
        }, ["playlist_id", "video_id"]),
    },
    {
        "id": "deployment.production", "provider": "hosting", "auth_type": "oauth_or_api_key",
        "permissions": ["deployments:write"], "cost_class": "connected_account_usage",
        "data_types": ["repository_metadata", "deployment"], "execution_environment": "hosted_api",
        "idempotency": "deployment_id", "timeout_seconds": 300, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Deploy one explicitly identified service at one explicitly identified commit.",
        "input_schema": _schema({
            "service_id": _string("Connected hosting service ID.", maximum=200),
            "commit_id": _string("Commit SHA to deploy.", maximum=64, pattern=r"^[0-9a-fA-F]{7,64}$"),
            "clear_cache": {"type": "boolean", "description": "Whether to clear the build cache."},
        }, ["service_id", "commit_id"]),
    },
    {
        "id": "trading.order.submit", "provider": "exchange", "auth_type": "exchange_api_key",
        "permissions": ["trade:write"], "cost_class": "financial_risk",
        "data_types": ["market_order", "account_order"], "execution_environment": "hosted_api",
        "idempotency": "client_order_id", "timeout_seconds": 30, "approval": "explicit_per_action",
        "status": "planned", "enabled": False,
        "description": "Submit an exchange order only after displaying the complete order and receiving approval.",
        "input_schema": _schema({
            "exchange": _string("Connected exchange identifier.", maximum=80),
            "symbol": _string("Exact exchange trading pair.", maximum=40),
            "side": _string("Order side.", maximum=8, enum=["buy", "sell"]),
            "order_type": _string("Order type.", maximum=12, enum=["market", "limit"]),
            "quantity": _string("Exact base-asset quantity as a decimal string.", maximum=40, pattern=r"^[0-9]+(?:\.[0-9]+)?$"),
            "price": _string("Required for limit orders; exact quote price as a decimal string.", maximum=40, pattern=r"^[0-9]+(?:\.[0-9]+)?$"),
            "client_order_id": _string("Unique client-generated idempotency key.", maximum=64),
        }, ["exchange", "symbol", "side", "order_type", "quantity", "client_order_id"]),
    },
    {
        "id": "local.python.execute", "provider": "pyodide", "auth_type": "none",
        "permissions": ["sandbox:execute"], "cost_class": "local_browser_compute",
        "data_types": ["user_supplied_code", "analysis_output"], "execution_environment": "browser",
        "idempotency": "execution_id", "timeout_seconds": 60, "approval": "workspace_consent",
        "status": "planned", "enabled": False,
        "description": "Run user-approved Python code in an isolated browser sandbox without server-side secrets.",
        "input_schema": _schema({
            "code": _string("Python source code.", maximum=20_000),
        }, ["code"]),
    },
]


def validate_tool_arguments(tool_id: str, arguments: dict[str, Any]) -> None:
    """Validate the flat JSON Schema subset used by approval-gated tool contracts."""
    tool = next((item for item in TOOL_MANIFEST if item["id"] == tool_id), None)
    if tool is None:
        raise ValueError("Unknown tool contract.")
    schema = tool["input_schema"]
    if not isinstance(arguments, dict):
        raise ValueError("Tool parameters must be a JSON object.")
    properties = schema["properties"]
    unknown = set(arguments) - set(properties)
    if unknown:
        raise ValueError(f"Unexpected parameter(s): {', '.join(sorted(unknown))}.")
    missing = set(schema["required"]) - set(arguments)
    if missing:
        raise ValueError(f"Missing required parameter(s): {', '.join(sorted(missing))}.")
    for name, value in arguments.items():
        rule = properties[name]
        expected = rule["type"]
        valid = (
            isinstance(value, str) if expected == "string" else
            isinstance(value, bool) if expected == "boolean" else
            isinstance(value, int) and not isinstance(value, bool) if expected == "integer" else
            isinstance(value, list) if expected == "array" else
            False
        )
        if not valid:
            raise ValueError(f"Parameter '{name}' must be {expected}.")
        if expected == "string":
            if len(value) < rule.get("minLength", 0) or len(value) > rule.get("maxLength", 1_000_000):
                raise ValueError(f"Parameter '{name}' has an invalid length.")
            if "enum" in rule and value not in rule["enum"]:
                raise ValueError(f"Parameter '{name}' must be one of: {', '.join(rule['enum'])}.")
            if rule.get("minLength", 0) > 0 and not value.strip():
                raise ValueError(f"Parameter '{name}' cannot be blank.")
            if "pattern" in rule and not re.fullmatch(rule["pattern"], value):
                raise ValueError(f"Parameter '{name}' has an invalid format.")
            if tool_id == "trading.order.submit" and name in {"quantity", "price"}:
                try:
                    if Decimal(value) <= 0:
                        raise ValueError(f"Parameter '{name}' must be greater than zero.")
                except InvalidOperation as exc:
                    raise ValueError(f"Parameter '{name}' must be a valid decimal.") from exc
        elif expected == "integer":
            if value < rule.get("minimum", value) or value > rule.get("maximum", value):
                raise ValueError(f"Parameter '{name}' is outside its allowed range.")
        elif expected == "array":
            if len(value) > rule.get("maxItems", 1_000_000):
                raise ValueError(f"Parameter '{name}' contains too many items.")
            item_rule = rule.get("items", {})
            if item_rule.get("type") == "string" and any(
                not isinstance(item, str) or len(item) > item_rule.get("maxLength", 1_000_000)
                for item in value
            ):
                raise ValueError(f"Parameter '{name}' must contain only valid strings.")
    if tool_id == "trading.order.submit":
        order_type = arguments.get("order_type")
        has_price = "price" in arguments
        if order_type == "limit" and not has_price:
            raise ValueError("Limit orders require an explicit price.")
        if order_type == "market" and has_price:
            raise ValueError("Market orders must not include a limit price.")


def list_tools() -> list[dict[str, Any]]:
    """Return deep copies so callers cannot mutate the process-wide manifest."""
    return deepcopy(TOOL_MANIFEST)
