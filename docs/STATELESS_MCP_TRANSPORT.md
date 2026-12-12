# Stateless MCP Transport

**Status:** Initial transport implementation. The only callable MCP tools are read-only Council inspection tools.

## Endpoint

- HTTP method: `POST`
- Path: `/mcp`
- Protocol: Model Context Protocol `2026-07-28`
- Transport: stateless Streamable HTTP
- Authentication: server-side Council gateway secret; the endpoint fails closed when the secret is missing. Keep `REQUIRE_GATEWAY_SECRET=true` in hosted environments.

The transport does not create an MCP session, issue a session ID, or depend on sticky routing. Every request carries protocol metadata in `params._meta`.

## Required headers

Every request must include:

- `Content-Type: application/json`
- `Accept: application/json, text/event-stream`
- `MCP-Protocol-Version: 2026-07-28`
- `Mcp-Method: <JSON-RPC method>`
- `Mcp-Name: <tool name>` for `tools/call`

The protocol-version and method headers are checked against the JSON-RPC body. Tool calls also require the name header to match `params.name`. Browser origins are checked against `CORS_ORIGINS`; requests with no Origin header are accepted subject to gateway authentication.

Every request must include the standard metadata fields:

```json
{
  "io.modelcontextprotocol/protocolVersion": "2026-07-28",
  "io.modelcontextprotocol/clientInfo": {
    "name": "your-client",
    "version": "1.0.0"
  },
  "io.modelcontextprotocol/clientCapabilities": {}
}
```

## Supported methods

- `server/discover`: reports the supported protocol version, server identity and tools capability.
- `tools/list`: returns the implemented read-only tools.
- `tools/call`: invokes one of the read-only tools below.

### Callable tools

| Tool | Purpose |
|---|---|
| `council.providers.list` | Returns configured provider IDs, display names and model identifiers. Never returns API keys. |
| `council.integrations.list` | Returns the integration catalog and whether each adapter is enabled. |

Unknown tool names return a JSON-RPC invalid-params error. Tool calls with unexpected arguments return an MCP tool execution error.

## Safety boundary

- The endpoint exposes no GitHub write, YouTube upload/publish, deployment, exchange-order, or local-code execution adapter.
- Planned integrations in `api/app/tool_registry.py` are not automatically exposed by MCP.
- The catalog tool reports those integrations as disabled until a real adapter is implemented and tested.
- Approval records are stored durably in Neon, scoped by owner RLS, and protected by one-time capability-token hashes. An approval record is not an execution capability and does not trigger an external action.
- The MCP endpoint has no per-user identity or OAuth authorization server; the gateway key authenticates only the web/API boundary. Do not enable consequential tools until per-user MCP identity, provider credential isolation, execution-time approval revalidation, destination idempotency, immutable audit outcomes, and an explicit human approval UI are implemented.

## Current limitations

- JSON responses only; the endpoint does not stream MCP SSE responses.
- No `subscriptions/listen`, resources, prompts, tasks, or notifications.
- No OAuth authorization server or per-user MCP identity; browser sign-in is not wired into the Council workspace.
- The two inspection tools are intentionally read-only and require no tool-level approval.

## Protocol references

- [MCP 2026-07-28 Streamable HTTP](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx)
- [MCP 2026-07-28 server discovery](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/discover.mdx)
- [MCP 2026-07-28 tools](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx)
