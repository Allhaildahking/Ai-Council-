# Security hardening status

This repository currently has no checkout/payment, coupon, user-upload, or application-managed signup/OTP implementation. Those checks are therefore not applicable to the current codebase; they must be implemented securely if those features are introduced.

## Enforced in the API

- Gateway-protected routes now fail closed when `COUNCIL_GATEWAY_SECRET` is missing. Configure the same high-entropy secret in the API service and the web service. The web proxy forwards it server-side; never use a `NEXT_PUBLIC_` variable.
- Approval create/read/decision endpoints require a verified Neon user as well as the gateway secret. Approval records are scoped to the authenticated user in the current in-memory store, and the client-provided `requested_by` value is ignored.
- Client-supplied assistant turns are discarded from prior context. Only user-authored context is accepted. Assistant history must come from trusted server-side persistence before it can be restored.
- The API now applies a per-client-IP Council throttle (6/minute, 30/hour) as a defense-in-depth control.

## Deployment actions still required

1. Set a random secret of at least 32 bytes as `COUNCIL_GATEWAY_SECRET` on both Render services. Keep it server-side. Do not set it as `NEXT_PUBLIC_*`.
2. Confirm the web service's server-side `COUNCIL_GATEWAY_SECRET` matches the API value. Without it, API gateway routes intentionally return 503.
3. The API throttle is process-local and is not a distributed limiter. Add an edge/shared limiter (Render edge controls or Redis) before scaling to multiple API workers. The web proxy's in-memory limiter is also process-local.
4. Neon Managed Auth owns login and OTP. Configure provider-side per-account/IP limits and lockout protections in Neon Auth; this repository does not implement login or OTP endpoints.
5. The approval store is still process-local and ephemeral. User ownership is enforced, but approvals are not durable across restarts or multiple workers. Before enabling any real tool execution, move approval reads/writes/decisions to the existing Neon `action_approvals` table and enforce its RLS/decision RPC. Tool execution remains disabled today.
6. Verify the production host denies `/.git/*`, `/.env`, and `/api/.env`; run GitHub secret scanning/push protection and a full history secret scan. A repository audit cannot prove host routing or secret history safety.
7. No payment webhooks, coupons, upload endpoint, or application role assignment exist yet. When added: verify provider signatures against the raw body, enforce replay/idempotency, calculate prices server-side, atomically redeem coupons, assign roles server-side, and validate uploaded bytes/size/type/storage ownership.
8. Keep SQL parameterized and React-escaped. No unsafe SQL construction or raw HTML sink was identified in the audited paths.

## Important boundary

This hardening does not make the application ready for real-world autonomous writes. Gateway auth and user-scoped approval records are necessary controls, but the approval persistence and distributed rate-limit deployment actions above must be completed before connecting privileged write adapters.
