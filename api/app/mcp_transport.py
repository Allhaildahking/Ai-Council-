"""Stateless MCP Streamable HTTP request handling for protocol 2026-07-28."""
from __future__ import annotations

import json
from typing import Any

from app.github_public import GitHubPublicError, get_public_repository, read_public_file

PROTOCOL_VERSION = "2026-07-28"
SERVER_NAME = "AI Council"
SERVER_VERSION = "0.5.0"

_EMPTY_SCHEMA = {"type": "object", "properties": {}, "additionalProperties": False}
_REPO_SCHEMA = {
    "type": "object",
    "properties": {
        "owner": {"type": "string", "minLength": 1, "maxLength": 39},
        "repository": {"type": "string", "minLength": 1, "maxLength": 100},
    },
    "required": ["owner", "repository"],
    "additionalProperties": False,
}
_FILE_SCHEMA = {
    "type": "object",
    "properties": {
        "owner": {"type": "string", "minLength": 1, "maxLength": 39},
        "repository": {"type": "string", "minLength": 1, "maxLength": 100},
        "path": {"type": "string", "minLength": 1, "maxLength": 500},
        "ref": {"type": "string", "minLength": 1, "maxLength": 200},
    },
    "required": ["owner", "repository", "path"],
    "additionalProperties": False,
}

MCP_TOOLS = [
    {
        "name": "council.providers.list",
        "description": "List configured AI model providers. Returns model identifiers only, never credentials.",
        "inputSchema": _EMPTY_SCHEMA,
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "council.integrations.list",
        "description": "List planned integrations and their actual enabled state.",
        "inputSchema": _EMPTY_SCHEMA,
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "github.public_repo.get",
        "description": "Read metadata for a public GitHub repository. Private repositories and account linking are not supported by this initial adapter.",
        "inputSchema": _REPO_SCHEMA,
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": True},
    },
    {
        "name": "github.public_repo.read_file",
        "description": "Read one UTF-8 text file (up to 64 KiB) from a public GitHub repository. No write operations or credentials are used.",
        "inputSchema": _FILE_SCHEMA,
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": True},
    },
]


def _error(request_id: Any, code: int, message: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def _success(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _tool_result(request_id: Any, value: Any) -> dict[str, Any]:
    rendered = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return _success(request_id, {
        "resultType": "complete",
        "content": [{"type": "text", "text": rendered}],
        "structuredContent": value,
        "isError": False,
    })


def _tool_error(request_id: Any, message: str) -> dict[str, Any]:
    return _success(request_id, {
        "resultType": "complete",
        "content": [{"type": "text", "text": message}],
        "isError": True,
    })


def handle_mcp_request(
    payload: Any,
    *,
    protocol_header: str,
    method_header: str,
    name_header: str,
    providers: list[dict[str, Any]],
    integration_manifest: list[dict[str, Any]],
) -> tuple[dict[str, Any], int]:
    if not isinstance(payload, dict):
        return _error(None, -32600, "Invalid Request"), 400

    request_id = payload.get("id")
    if payload.get("jsonrpc") != "2.0" or "id" not in payload or isinstance(request_id, bool) or not isinstance(request_id, (str, int)):
        return _error(request_id, -32600, "Invalid Request"), 400

    method = payload.get("method")
    params = payload.get("params", {})
    if not isinstance(method, str) or not isinstance(params, dict):
        return _error(request_id, -32600, "Invalid Request"), 400

    if not method_header or method_header != method:
        return _error(request_id, -32020, "HeaderMismatch", {"header": "Mcp-Method", "expected": method}), 400

    meta = params.get("_meta")
    if not isinstance(meta, dict):
        return _error(request_id, -32600, "Request metadata is required."), 400
    requested_version = meta.get("io.modelcontextprotocol/protocolVersion")
    if not isinstance(meta.get("io.modelcontextprotocol/clientInfo"), dict) or not isinstance(meta.get("io.modelcontextprotocol/clientCapabilities"), dict):
        return _error(request_id, -32600, "Client metadata is incomplete."), 400
    if not protocol_header or protocol_header != requested_version:
        return _error(request_id, -32020, "HeaderMismatch", {"header": "MCP-Protocol-Version"}), 400
    if requested_version != PROTOCOL_VERSION:
        return _error(request_id, -32022, "Unsupported protocol version", {
            "supported": [PROTOCOL_VERSION], "requested": requested_version,
        }), 400

    if method == "server/discover":
        return _success(request_id, {
            "resultType": "complete",
            "supportedVersions": [PROTOCOL_VERSION],
            "capabilities": {"tools": {}},
            "_meta": {"io.modelcontextprotocol/serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}},
            "instructions": (
                "AI Council exposes read-only inspection tools and public GitHub repository reads. "
                "Private GitHub account linking is not implemented. Consequential actions remain disabled "
                "and require a separate human approval workflow."
            ),
            "ttlMs": 300_000,
            "cacheScope": "private",
        }), 200

    if method == "tools/list":
        return _success(request_id, {"resultType": "complete", "tools": MCP_TOOLS, "ttlMs": 30_000, "cacheScope": "private"}), 200

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or name_header != name:
            return _error(request_id, -32020, "HeaderMismatch", {"header": "Mcp-Name"}), 400

        schemas = {tool["name"]: tool["inputSchema"] for tool in MCP_TOOLS}
        if name not in schemas:
            return _error(request_id, -32602, f"Unknown tool: {name}"), 200
        if not isinstance(arguments, dict):
            return _tool_error(request_id, "Tool arguments must be an object."), 200
        schema = schemas[name]
        allowed = set(schema["properties"])
        if set(arguments) - allowed:
            return _tool_error(request_id, "Unexpected tool argument(s)."), 200
        missing = set(schema.get("required", [])) - set(arguments)
        if missing:
            return _tool_error(request_id, f"Missing required argument(s): {', '.join(sorted(missing))}."), 200
        if name in {"council.providers.list", "council.integrations.list"} and arguments:
            return _tool_error(request_id, "This read-only tool accepts no arguments."), 200

        if name == "council.providers.list":
            safe_providers = [{"id": item.get("id"), "name": item.get("name"), "model": item.get("model")} for item in providers]
            return _tool_result(request_id, {"providers": safe_providers, "count": len(safe_providers)}), 200

        if name == "council.integrations.list":
            safe_integrations = [{
                "id": item.get("id"), "provider": item.get("provider"), "description": item.get("description"),
                "status": item.get("status"), "enabled": bool(item.get("enabled", False)),
                "approval": item.get("approval"), "cost_class": item.get("cost_class"),
            } for item in integration_manifest]
            return _tool_result(request_id, {
                "integrations": safe_integrations,
                "enabled_count": sum(1 for item in safe_integrations if item["enabled"]),
            }), 200

        try:
            if name == "github.public_repo.get":
                value = get_public_repository(arguments["owner"], arguments["repository"])
            else:
                value = read_public_file(
                    arguments["owner"], arguments["repository"], arguments["path"], arguments.get("ref")
                )
            return _tool_result(request_id, value), 200
        except GitHubPublicError as exc:
            return _tool_error(request_id, str(exc)), 200

    return _error(request_id, -32601, "Method not found"), 404
