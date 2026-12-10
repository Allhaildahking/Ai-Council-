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
- [x] Add a conservative shared in-process council-start throttle.
- [x] Save and reopen up to 30 completed or interrupted sessions in the current browser.
- [x] Present provider availability, actual response counts and honest usage limitations without inventing spend or consensus.
- [x] Provide a responsive, flat dark workspace and automated API/frontend build checks.

## Stage One boundaries

The session archive is browser-local. It is not cloud persistence, cross-device sync or a private account workspace. There is no database configured for this application, and the app has no user authentication. The hosted web API routes are public and use a process-local shared throttle (six starts per minute and 30 per hour). Gateway authentication prevents direct calls to the provider API, but this throttle is not a durable per-user quota or a substitute for end-user authentication and a shared rate-limit service.

Provider token usage and billing data are not consistently available across the configured endpoints. The app enforces request-size, provider-count, round and output targets, but it does not claim to provide a dollar-denominated spend ceiling.

Research and trading modes currently shape model instructions only; they do not provide live web, market-data or external-tool access. Autonomous mode is a bounded council run, not an unrestricted agent loop. The session summary is factual UI telemetry, not a separate moderator model or a consensus engine.

## Stage Two entry criteria

Before adding project memory, multi-user workspaces or external integrations, add user authentication, database-backed session ownership, durable distributed rate limiting, provider usage/cost accounting where available, and explicit permission/approval controls for connected tools.
