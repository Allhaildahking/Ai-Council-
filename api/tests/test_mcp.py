import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture(autouse=True)
def configure_test_gateway(monkeypatch):
    monkeypatch.setenv("COUNCIL_GATEWAY_SECRET", "test-secret")


CLIENT_META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientInfo": {"name": "mcp-test-client", "version": "1.0.0"},
    "io.modelcontextprotocol/clientCapabilities": {},
}


def mcp_request(method, params=None, request_id=1, name=None, **header_overrides):
    headers = {
        "Accept": "application/json, text/event-stream",
        "x-council-gateway-key": "test-secret",
        "MCP-Protocol-Version": "2026-07-28",
        "Mcp-Method": method,
    }
    if name is not None:
        headers["Mcp-Name"] = name
    headers.update(header_overrides)
    return TestClient(main.app).post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": {**(params or {}), "_meta": CLIENT_META},
        },
    )


def test_mcp_server_discover_advertises_stateless_protocol():
    response = mcp_request("server/discover")
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["supportedVersions"] == ["2026-07-28"]
    assert result["capabilities"] == {"tools": {}}
    assert result["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "AI Council"


def test_mcp_tools_list_exposes_only_implemented_read_only_tools():
    response = mcp_request("tools/list")
    assert response.status_code == 200
    tools = response.json()["result"]["tools"]
    assert {tool["name"] for tool in tools} == {
        "council.providers.list",
        "council.integrations.list",
    }
    assert all(tool["annotations"]["readOnlyHint"] for tool in tools)


def test_mcp_provider_tool_returns_no_credentials(monkeypatch):
    monkeypatch.setattr(main, "configured_providers", lambda: [
        {
            "id": "alpha",
            "name": "Alpha",
            "model": "alpha-v1",
            "api_key": "must-never-leak",
        }
    ])
    response = mcp_request(
        "tools/call",
        {"name": "council.providers.list", "arguments": {}},
        name="council.providers.list",
    )
    assert response.status_code == 200
    result = response.json()["result"]["structuredContent"]
    assert result == {
        "providers": [{"id": "alpha", "name": "Alpha", "model": "alpha-v1"}],
        "count": 1,
    }
    assert "must-never-leak" not in response.text


def test_mcp_integration_catalog_marks_unimplemented_adapters_disabled():
    response = mcp_request(
        "tools/call",
        {"name": "council.integrations.list", "arguments": {}},
        name="council.integrations.list",
    )
    assert response.status_code == 200
    result = response.json()["result"]["structuredContent"]
    assert result["integrations"]
    assert result["enabled_count"] == 0
    assert all(item["enabled"] is False for item in result["integrations"])


def test_mcp_rejects_protocol_header_body_mismatch():
    response = mcp_request(
        "server/discover",
        **{"MCP-Protocol-Version": "2025-11-25"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32020


def test_mcp_reports_unsupported_protocol_version():
    meta = {**CLIENT_META, "io.modelcontextprotocol/protocolVersion": "2025-11-25"}
    response = TestClient(main.app).post(
        "/mcp",
        headers={
            "x-council-gateway-key": "test-secret",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25",
            "Mcp-Method": "server/discover",
        },
        json={"jsonrpc": "2.0", "id": 3, "method": "server/discover", "params": {"_meta": meta}},
    )
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == -32022
    assert error["data"]["supported"] == ["2026-07-28"]


def test_mcp_rejects_method_header_mismatch():
    response = mcp_request(
        "server/discover",
        **{"Mcp-Method": "tools/list"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32020


def test_mcp_requires_name_header_for_tool_calls():
    response = mcp_request(
        "tools/call",
        {"name": "council.providers.list", "arguments": {}},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32020


def test_mcp_rejects_unapproved_origin():
    response = mcp_request("server/discover", Origin="https://evil.example")
    assert response.status_code == 403


def test_mcp_requires_both_supported_response_types():
    response = TestClient(main.app).post(
        "/mcp",
        headers={
            "x-council-gateway-key": "test-secret",
            "Accept": "application/json",
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "server/discover",
        },
        json={
            "jsonrpc": "2.0",
            "id": 4,
            "method": "server/discover",
            "params": {"_meta": CLIENT_META},
        },
    )
    assert response.status_code == 406


def test_mcp_gateway_authentication_is_enforced(monkeypatch):
    monkeypatch.setenv("COUNCIL_GATEWAY_SECRET", "expected-secret")
    response = mcp_request("server/discover")
    assert response.status_code == 401

    response = TestClient(main.app).post(
        "/mcp",
        headers={
            "x-council-gateway-key": "expected-secret",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2026-07-28",
            "Mcp-Method": "server/discover",
        },
        json={
            "jsonrpc": "2.0",
            "id": 5,
            "method": "server/discover",
            "params": {"_meta": CLIENT_META},
        },
    )
    assert response.status_code == 200


def test_mcp_unknown_tool_returns_jsonrpc_invalid_params_error():
    response = mcp_request(
        "tools/call",
        {"name": "github.repository.read", "arguments": {"owner": "example", "repository": "repo"}},
        name="github.repository.read",
    )
    assert response.status_code == 200
    assert response.json()["error"]["code"] == -32602


def test_mcp_tool_call_result_uses_current_complete_result_shape():
    response = mcp_request(
        "tools/call",
        {"name": "council.integrations.list", "arguments": {}},
        name="council.integrations.list",
    )
    assert response.status_code == 200
    assert response.json()["result"]["resultType"] == "complete"
