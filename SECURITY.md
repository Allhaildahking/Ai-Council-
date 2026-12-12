# Security hardening status

This repository currently has no checkout/payment, coupon, user-upload, or application-managed signup/OTP implementation. Those checks are not applicable to the current codebase; they must be implemented securely before those features are introduced.

## Enforced in code

- Gateway-protected routes fail closed when `COUNCIL_GATEWAY_SECRET` is missing. The API and web services use the same server-side secret; it must never be exposed through `NEXT_PUBLIC_*`.
- Approval create/read/decision endpoints require a Neon-verified user JWT. Approval records are persisted in Neon `public.action_approvals`, protected by owner RLS, and use a one-way SHA-256 hash of a random capability token. The decision RPC checks owner, token hash, pending state, and expiry atomically.
- Council session CRUD requires a Neon-verified user JWT and is scoped by `council_sessions` owner RLS. The database trigger assigns ownership on insert and preserves it on update; clients cannot choose or transfer `user_id`. Session messages accept only user/assistant roles, and transcripts are bounded to 256 KB.
- The database trigger overwrites caller-supplied ownership and status, sets creation/expiry timestamps, and clears decision/execution/result fields on insert.
- Client-provided approval cost estimates are ignored; records say `not calculated by server` until an authoritative server-side cost calculation exists.
- Client-supplied assistant turns are discarded from prior context. Only user-authored context is accepted. Trusted assistant history must come from server-side persistence before it can be restored.
- Council and MCP endpoints are throttled by network address. Approval create/read/decision endpoints enforce both network-address and verified-Neon-account buckets; account identifiers are SHA-256 hashed before being used as limiter keys. All routes use an atomic Redis sliding-window limiter when `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` are configured. Without Redis, the bounded process-local fallback is not shared across workers or instances. If configured Redis fails, requests fail closed with 503.
- Tool adapters remain disabled. An approval records intent only; it does not execute an external action.

## Deployment state and remaining work

1. The Render API and web services have had `COUNCIL_GATEWAY_SECRET` rotated to the same high-entropy value, and the API's `REQUIRE_GATEWAY_SECRET` is set to `true`. Deploys were triggered for the current main commit to apply the rotation. Verify both deploys become live before relying on the rotated value.
2. The API service currently has no Upstash Redis credentials. Provision a shared Redis/Upstash REST database and set `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` on the API service to activate cross-worker rate limiting. Until then, both IP and account buckets are process-local and do not coordinate across instances.
3. Neon Managed Auth owns login and OTP. Configure provider-side per-account/IP limits and lockout protections in Neon Auth; this repository does not implement login or OTP endpoints.
4. Verify the production host denies `/.git/*`, `/.env`, and `/api/.env`; run GitHub secret scanning/push protection and a full history secret scan. A repository audit cannot prove host routing or historical secret safety.
5. No payment webhooks, coupons, upload endpoint, or application role assignment exist yet. When added: verify provider signatures against the raw body, enforce replay/idempotency, calculate prices server-side, atomically redeem coupons, assign roles server-side, and validate uploaded bytes/size/type/storage ownership.
6. Keep SQL parameterized and React-escaped. No unsafe SQL construction or raw HTML sink was identified in the audited paths.

## Important boundary

This hardening does not make the application ready for real-world autonomous writes. Approval persistence is durable, but adapters remain disabled by design. Before enabling any privileged write adapter, add an execution worker that re-checks the persisted approval immediately before execution, binds the exact request hash, enforces idempotency at the destination, and records immutable audit outcomes. Never let model output directly authorize an action.
