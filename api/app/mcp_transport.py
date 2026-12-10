"""Stateless MCP Streamable HTTP request handling for protocol 2026-07-28.

This transport exposes only implemented, read-only Council inspection tools.
Planned integrations remain in the REST catalog and are never advertised as
callable MCP tools until a real adapter exists.
"""
from __future__ import annotations

import json
from typing import Any

PROTOCOL_VERSION = "2026-07-28"
SERVER_NAME = "AI Council"
SERVER_VERSION = "0.4.0"

MCP_TOOLS = [
    {
        "name": "council.providers.list",
        "description": "List the AI model providers currently configured for this Council deployment. Returns names and model identifiers only; never returns credentials.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "council.integrations.list",
        "description": "List planned Council integrations and whether each adapter is actually enabled. Planned integrations cannot be executed.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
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


def handle_mcp_request(
    payload: Any,
    *,
    protocol_header: str,
    method_header: str,
    name_header: str,
    providers: list[dict[str, Any]],
    integration_manifest: list[dict[str, Any]],
) -> tuple[dict[str, Any], int]:
    """Validate a single stateless MCP JSON-RPC request and return body/status."""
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
    if not isinstance(meta.get("io.modelcontextprotocol/clientInfo"), dict) or not isinstance(
        meta.get("io.modelcontextprotocol/clientCapabilities"), dict
    ):
        return _error(request_id, -32600, "Client metadata is incomplete."), 400
    if not protocol_header or protocol_header != requested_version:
        return _error(request_id, -32020, "HeaderMismatch", {"header": "MCP-Protocol-Version"}), 400
    if requested_version != PROTOCOL_VERSION:
        return _error(
            request_id,
            -32022,
            "Unsupported protocol version",
            {"supported": [PROTOCOL_VERSION], "requested": requested_version},
        ), 400

    if method == "server/discover":
        return _success(request_id, {
            "resultType": "complete",
            "supportedVersions": [PROTOCOL_VERSION],
            "capabilities": {"tools": {}},
            "_meta": {"io.modelcontextprotocol/serverInfo": {
                "name": SERVER_NAME,
                "version": SERVER_VERSION,
            }},
            "instructions": (
                "AI Council exposes read-only deployment inspection tools. "
                "External integrations shown in the catalog are planned capabilities, not executable tools. "
                "All consequential actions require a separate human approval workflow."
            ),
            "ttlMs": 300_000,
            "cacheScope": "private",
        }), 200

    if method == "tools/list":
        return _success(request_id, {
            "resultType": "complete",
            "tools": MCP_TOOLS,
            "ttlMs": 30_000,
            "cacheScope": "private",
        }), 200

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or name_header != name:
            return _error(request_id, -32020, "HeaderMismatch", {"header": "Mcp-Name"}), 400
        if name not in {"council.providers.list", "council.integrations.list"}:
            return _error(request_id, -32602, f"Unknown tool: {name}"), 200
        if not isinstance(arguments, dict) or arguments:
            return _success(request_id, {
                "resultType": "complete",
                "content": [{"type": "text", "text": "This read-only tool accepts no arguments."}],
                "isError": True,
            }), 200

        if name == "council.providers.list":
            safe_providers = [
                {"id": item.get("id"), "name": item.get("name"), "model": item.get("model")}
                for item in providers
            ]
            return _tool_result(request_id, {"providers": safe_providers, "count": len(safe_providers)}), 200

        if name == "council.integrations.list":
            safe_integrations = [
                {
                    "id": item.get("id"),
                    "provider": item.get("provider"),
                    "description": item.get("description"),
                    "status": item.get("status"),
                    "enabled": bool(item.get("enabled", False)),
                    "approval": item.get("approval"),
                    "cost_class": item.get("cost_class"),
                }
                for item in integration_manifest
            ]
            return _tool_result(request_id, {
                "integrations": safe_integrations,
                "enabled_count": sum(1 for item in safe_integrations if item["enabled"]),
            }), 200


    return _error(request_id, -32601, "Method not found"), 404
