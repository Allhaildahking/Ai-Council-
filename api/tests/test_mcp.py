from fastapi.testclient import TestClient

from app import main
from app.github_public import GitHubPublicError

CLIENT_META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientInfo": {"name": "mcp-test-client", "version": "1.0.0"},
    "io.modelcontextprotocol/clientCapabilities": {},
}


def mcp_request(method, params=None, request_id=1, name=None, **header_overrides):
    headers = {
        "Accept": "application/json, text/event-stream",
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


def test_mcp_tools_list_exposes_public_github_read_tools():
    response = mcp_request("tools/list")
    assert response.status_code == 200
    tools = {tool["name"]: tool for tool in response.json()["result"]["tools"]}
    assert {
        "council.providers.list", "council.integrations.list",
        "github.public_repo.get", "github.public_repo.read_file",
    } == set(tools)
    assert all(tool["annotations"]["readOnlyHint"] for tool in tools.values())
    assert tools["github.public_repo.read_file"]["inputSchema"]["additionalProperties"] is False


def test_mcp_provider_tool_returns_no_credentials(monkeypatch):
    monkeypatch.setattr(main, "configured_providers", lambda: [{
        "id": "alpha", "name": "Alpha", "model": "alpha-v1", "api_key": "must-never-leak",
    }])
    response = mcp_request("tools/call", {"name": "council.providers.list", "arguments": {}},
                           name="council.providers.list")
    assert response.status_code == 200
    result = response.json()["result"]["structuredContent"]
    assert result == {"providers": [{"id": "alpha", "name": "Alpha", "model": "alpha-v1"}], "count": 1}
    assert "must-never-leak" not in response.text


def test_mcp_integration_catalog_marks_unimplemented_adapters_disabled():
    response = mcp_request("tools/call", {"name": "council.integrations.list", "arguments": {}},
                           name="council.integrations.list")
    result = response.json()["result"]["structuredContent"]
    assert result["integrations"]
    assert result["enabled_count"] == 0
    assert all(item["enabled"] is False for item in result["integrations"])


def test_mcp_public_github_repo_tool_returns_metadata(monkeypatch):
    from app import mcp_transport
    monkeypatch.setattr(mcp_transport, "get_public_repository", lambda owner, repository: {
        "full_name": f"{owner}/{repository}", "visibility": "public",
    })
    response = mcp_request("tools/call", {
        "name": "github.public_repo.get", "arguments": {"owner": "octocat", "repository": "repo"},
    }, name="github.public_repo.get")
    assert response.status_code == 200
    assert response.json()["result"]["structuredContent"]["full_name"] == "octocat/repo"


def test_mcp_public_github_file_tool_returns_content(monkeypatch):
    from app import mcp_transport
    monkeypatch.setattr(mcp_transport, "read_public_file", lambda *args: {
        "repository": "octocat/repo", "path": "README.md", "content": "Hello",
    })
    response = mcp_request("tools/call", {
        "name": "github.public_repo.read_file",
        "arguments": {"owner": "octocat", "repository": "repo", "path": "README.md"},
    }, name="github.public_repo.read_file")
    assert response.status_code == 200
    assert response.json()["result"]["structuredContent"]["content"] == "Hello"


def test_mcp_github_tool_reports_safe_errors(monkeypatch):
    from app import mcp_transport
    def fail(*args, **kwargs):
        raise GitHubPublicError("Repository or file not found, or it is not public.")
    monkeypatch.setattr(mcp_transport, "get_public_repository", fail)
    response = mcp_request("tools/call", {
        "name": "github.public_repo.get", "arguments": {"owner": "octocat", "repository": "missing"},
    }, name="github.public_repo.get")
    assert response.status_code == 200
    assert response.json()["result"]["isError"] is True
    assert "not public" in response.json()["result"]["content"][0]["text"]


def test_mcp_github_tool_rejects_unknown_arguments():
    response = mcp_request("tools/call", {
        "name": "github.public_repo.get",
        "arguments": {"owner": "octocat", "repository": "repo", "token": "should-not-be-accepted"},
    }, name="github.public_repo.get")
    assert response.json()["result"]["isError"] is True


def test_mcp_rejects_protocol_header_body_mismatch():
    response = mcp_request("server/discover", **{"MCP-Protocol-Version": "2025-11-25"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32020


def test_mcp_reports_unsupported_protocol_version():
    meta = {**CLIENT_META, "io.modelcontextprotocol/protocolVersion": "2025-11-25"}
    response = TestClient(main.app).post("/mcp", headers={
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2025-11-25", "Mcp-Method": "server/discover",
    }, json={"jsonrpc": "2.0", "id": 3, "method": "server/discover", "params": {"_meta": meta}})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32022


def test_mcp_rejects_method_header_mismatch():
    response = mcp_request("server/discover", **{"Mcp-Method": "tools/list"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32020


def test_mcp_requires_name_header_for_tool_calls():
    response = mcp_request("tools/call", {"name": "council.providers.list", "arguments": {}})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32020


def test_mcp_rejects_unapproved_origin():
    response = mcp_request("server/discover", Origin="https://evil.example")
    assert response.status_code == 403


def test_mcp_requires_both_supported_response_types():
    response = TestClient(main.app).post("/mcp", headers={
        "Accept": "application/json", "MCP-Protocol-Version": "2026-07-28",
        "Mcp-Method": "server/discover",
    }, json={"jsonrpc": "2.0", "id": 4, "method": "server/discover", "params": {"_meta": CLIENT_META}})
    assert response.status_code == 406


def test_mcp_gateway_authentication_is_enforced(monkeypatch):
    monkeypatch.setenv("COUNCIL_GATEWAY_SECRET", "expected-secret")
    assert mcp_request("server/discover").status_code == 401
    response = TestClient(main.app).post("/mcp", headers={
        "x-council-gateway-key": "expected-secret", "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "server/discover",
    }, json={"jsonrpc": "2.0", "id": 5, "method": "server/discover", "params": {"_meta": CLIENT_META}})
    assert response.status_code == 200


def test_mcp_unknown_tool_returns_jsonrpc_invalid_params_error():
    response = mcp_request("tools/call", {
        "name": "github.repository.read", "arguments": {"owner": "example", "repository": "repo"},
    }, name="github.repository.read")
    assert response.status_code == 200
    assert response.json()["error"]["code"] == -32602


def test_mcp_tool_call_result_uses_current_complete_result_shape():
    response = mcp_request("tools/call", {"name": "council.integrations.list", "arguments": {}},
                           name="council.integrations.list")
    assert response.status_code == 200
    assert response.json()["result"]["resultType"] == "complete"
