# Stage One — Acceptance and Boundaries

Stage One is the usable multi-model council prototype. It proves that several real model providers can participate in one bounded, shared discussion without fabricated identities or forced agreement.

## Acceptance checklist

- [x] Connect real OpenAI-compatible providers using server-side credentials.
- [x] Expose no more than five configured providers to a council session.
- [x] Keep every first-round response independent; share the complete transcript from round two onward.
- [x] Run bounded sequential turns across up to five rounds.
- [x] Stream events to the client as they arrive.
- [x] Allow the user to interrupt an active stream.
- [x] Isolate provider failures so one unavailable provider does not erase successful replies.
- [x] Retry transient 429 and 5xx responses with bounded delays; respect reasonable Retry-After values.
- [x] Preserve reasoning headroom for the configured Flint provider while constraining visible output.
- [x] Enforce request validation, provider-count limits, round limits and per-model output targets.
- [x] Protect provider-backed API routes with a server-only gateway secret in the hosted deployment.
- [x] Add per-IP Council/MCP throttling, with an optional atomic Upstash Redis backend and a bounded process-local fallback.
- [x] Save and reopen up to 30 completed or interrupted sessions in the current browser.
- [x] Present provider availability, actual response counts and honest usage limitations without inventing spend or consensus.
- [x] Provide a responsive, flat dark workspace and automated API/frontend build checks.

## Stage One boundaries

The session archive in the current UI is still browser-local. A durable Neon `council_sessions` table and authenticated list/create/read/update/delete API now exist with owner RLS, but the browser sign-in and history-sync experience is not wired yet. It is therefore not yet a private, cross-device workspace. Neon Managed Better Auth and the Neon Data API are configured for backend identity verification and durable approval records, but browser sign-in is not wired into the Council workspace and session ownership is not implemented. The hosted Council route remains publicly reachable through the web proxy and is throttled by network address. The current Render API has no Upstash Redis credentials, so the bounded fallback does not coordinate across workers or instances. Approval endpoints additionally apply verified-account buckets, but those are also process-local until Redis is configured. Gateway authentication protects the API from direct unauthenticated provider calls; it does not authenticate end users of the web app.

Provider token usage and billing data are not consistently available across the configured endpoints. The app enforces request-size, provider-count, round and output targets, but it does not claim to provide a dollar-denominated spend ceiling.

Research and trading modes currently shape model instructions only; they do not provide live web, market-data or external-tool access. Autonomous mode is a bounded council run, not an unrestricted agent loop. The session summary is factual UI telemetry, not a separate moderator model or a consensus engine.

## Stage Two entry criteria

The backend identity and approval foundation is in place. Before opening multi-user workspaces or enabling consequential integrations, complete browser sign-in and sign-out, database-backed session ownership and history, shared Redis rate limiting in production, provider usage/cost accounting where available, and a user-facing permission/approval experience. Keep every external write adapter disabled until an execution worker revalidates the exact durable approval immediately before acting and records an immutable outcome.
