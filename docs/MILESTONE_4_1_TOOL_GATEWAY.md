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

Backend user identity is verified through Neon Managed Better Auth via the Neon Data API; the API does not trust unsigned JWT claims. Approval rows are durable in Neon, scoped by owner RLS, and protected by a one-time capability token whose SHA-256 hash is stored. The decision RPC checks owner, token hash, pending status and expiry atomically.

The browser sign-in experience is not yet wired into the Council workspace, and no connected account or write adapter is available. Approval creation/verification/decision requires both the private gateway key and a Neon-verified user JWT. The gateway secret is a server-to-server control, not end-user authentication. Keep `REQUIRE_GATEWAY_SECRET=true` in production.

Do not enable production writes until an execution worker re-checks the exact persisted approval immediately before execution, binds the request hash, enforces destination idempotency, and records immutable outcomes. A user-facing approval flow, audit retention policy, and account/session lifecycle controls still need to ship. No OAuth access token or API key is stored by the approval manager.

## MCP 2026-07-28 implementation

The repository now includes a stateless Streamable HTTP transport at `POST /mcp`. It supports `server/discover`, `tools/list`, and `tools/call` for exactly two read-only inspection tools:

- `council.providers.list`
- `council.integrations.list`

The endpoint requires the Council gateway secret in the hosted deployment, validates protocol/method/name headers against the JSON-RPC request, checks browser Origin against `CORS_ORIGINS`, and applies IP-based rate limits. It does not create transport sessions or issue session IDs. See [Stateless MCP Transport](STATELESS_MCP_TRANSPORT.md) for the wire contract.

The transport does not expose GitHub write, YouTube upload/publish, deployment, exchange-order, or local-code execution. The integration manifest is descriptive only; planned integrations are not callable MCP tools. There is no per-user MCP identity or OAuth authorization server yet. Keep the transport read-only until per-user MCP identity, scoped credentials, execution-time approval revalidation, destination idempotency, immutable audit outcomes and a human approval UI are complete.

## YouTube OAuth and partial success

Request the narrowest OAuth scope that supports the selected operation. The method-specific YouTube documentation currently lists `youtube.upload` as an accepted scope for `thumbnails.set`. `playlistItems.insert` and `videos.update` list broader scopes such as `youtube` or `youtube.force-ssl` (and partner scopes where applicable). Do not assume one scope authorizes every workflow step.

Treat upload, thumbnail, metadata update and playlist insertion as separately reported operations. If a non-upload quota bucket is exhausted after a successful `videos.insert`, preserve the successful upload result and offer the remaining steps as manual follow-up. Handle `403 quotaExceeded` without retry loops. Verify quota allocation and scopes against the live Google documentation before shipping the YouTube connector.

## Not included

- Additional MCP tools, resources, prompts, tasks, notifications, and OAuth authorization.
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
