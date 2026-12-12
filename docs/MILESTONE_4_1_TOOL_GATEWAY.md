# Milestone 4.1 — Tool Gateway and Approval Foundation

**Status:** Typed tool contracts and durable Neon approval/identity foundation are implemented. This is not a connected tool executor; all external write adapters remain disabled.

## Implemented in this milestone

- Each planned integration now has a machine-readable JSON input schema, including required fields, enums, type constraints and bounded lengths.
- Approval creation validates parameters against the exact tool contract and rejects unknown or missing fields. Limit orders require an explicit positive price; market orders reject a limit price. Video uploads are constrained to private visibility so publishing remains a separate approval.

- A typed capability manifest at `api/app/tool_registry.py`.
- `GET /api/v1/tools` reports declared capabilities and explicitly reports `execution_enabled: false`.
- `POST /api/v1/approvals` creates a short-lived approval record for an allowlisted consequential action.
- `POST /api/v1/approvals/{approval_id}/verify` checks the record using its bearer approval token.
- `POST /api/v1/approvals/{approval_id}/decision` records approve/reject decisions.
- Approval records are persisted in Neon `public.action_approvals`, expire after 15 minutes, and are protected by owner RLS plus a one-time capability token whose SHA-256 hash is stored. Decisions are recorded atomically by a database RPC; approval data survives API restarts.
- Approval decisions do not execute actions. There are no GitHub, YouTube, deployment, or trading write adapters in this milestone. The approval API requires both the private gateway key and a Neon-verified user JWT.
- Auto-Summary can be switched off per Council request. The default is ON for multi-round sessions and OFF for one-round quick checks. The preference is stored locally on the device.

## Approval API contract

Create an approval:

```http
POST /api/v1/approvals
Content-Type: application/json

{
  "action": "github.pull_request.create",
  "tool_id": "github.pull_request.create",
  "target": "owner/repository",
  "parameters": {"head": "feature-branch", "base": "main", "title": "Review proposed change"},
  "estimated_cost": "no direct charge expected",
  "requested_by": "unverified-client"
}
```

The response includes an opaque `approval_id`, a one-time `approval_token`, the exact action/target/parameters, status and expiry. Treat the token as a bearer secret; do not put it in URLs, logs, transcripts or analytics.

Verify with `POST /api/v1/approvals/{approval_id}/verify` and body `{"approval_token":"..." }`. Record the user's decision with `POST /api/v1/approvals/{approval_id}/decision` and body `{"approval_token":"...", "decision":"approved"}` (or `rejected`). Decisions are immutable and a second decision attempt is rejected. The action and tool identifiers must match the allowlist.

## Security and persistence boundary

The current app has no user authentication, per-user authorization, durable database, or encrypted server-side credential vault. Approval IDs and random bearer tokens provide a short-lived capability check, not user identity. The store is process-local and records are lost on restart or when a request reaches another process. Do not use this foundation as a production multi-user approval service until durable storage, authenticated ownership, audit retention, CSRF/origin protections where relevant, and revocation are implemented.

The API's existing gateway-secret behavior is unchanged. If `REQUIRE_GATEWAY_SECRET=true`, the gateway secret must be configured. No OAuth access token or API key is stored by the approval manager.

## MCP 2026-07-28 implementation notes

When an MCP adapter is added, use stateless Streamable HTTP requests and do not depend on `Mcp-Session-Id` or sticky sessions. The transport contract should include:

- `MCP-Protocol-Version: 2026-07-28` on each modern request.
- `Accept: application/json, text/event-stream` on Streamable HTTP POST requests.
- `Mcp-Method` and, for named operations, `Mcp-Name`; validate them against the JSON-RPC body.
- Support the `server/discover` capability/version discovery RPC.
- For elicitation, return `resultType: "input_required"` with `inputRequests`; the client retries the original call with `inputResponses` and the echoed request state.
- Keep workflow state in explicit, opaque application task handles, not transport sessions.
- Do not resume a dropped 2026-07-28 SSE response with `Last-Event-ID`. Re-issue the request with a new JSON-RPC request ID and make side-effecting operations idempotent.

These are design requirements only; this FastAPI REST service does not yet implement MCP transport.

## YouTube OAuth and partial success

Request the narrowest OAuth scope that supports the selected operation. The method-specific YouTube documentation currently lists `youtube.upload` as an accepted scope for `thumbnails.set`. `playlistItems.insert` and `videos.update` list broader scopes such as `youtube` or `youtube.force-ssl` (and partner scopes where applicable). Do not assume one scope authorizes every workflow step.

Treat upload, thumbnail, metadata update and playlist insertion as separately reported operations. If a non-upload quota bucket is exhausted after a successful `videos.insert`, preserve the successful upload result and offer the remaining steps as manual follow-up. Handle `403 quotaExceeded` without retry loops. Verify quota allocation and scopes against the live Google documentation before shipping the YouTube connector.

## Not included

- MCP server/transport adapter or actual `server/discover` endpoint.
- Connected OAuth flows or BYOK credential vault.
- Persistent project tasks and user-facing activity/audit history. Approval rows are durable, but approval execution outcomes and integration audit events are not yet wired into a complete user-facing workflow.
- Cross-worker rate-limit coordination in the current deployment until Upstash Redis credentials are configured.
- Tool execution adapters or frontend approval dialog.
- On-demand summary of an already completed transcript; enabling Auto-Summary applies to the next Council request.

## Acceptance checks

- Manifest never claims an unimplemented adapter is enabled.
- Approval creation rejects actions outside the allowlist.
- Decision requires the exact bearer token and a pending, unexpired record.
- Approve/reject only changes approval state; it never calls a tool.
- Summary-disabled Council runs do not make the extra Moderator call.


## Tool contract validation milestone

The manifest is a contract catalogue, not an execution registry. The current validation layer accepts only the schema subset used by these contracts (objects, required properties, primitive types, enums, string patterns/lengths, bounded arrays and integer ranges). Every approval request must match its declared tool ID and schema before a pending approval can be created. These checks do not make any adapter executable and do not replace provider-side validation.
