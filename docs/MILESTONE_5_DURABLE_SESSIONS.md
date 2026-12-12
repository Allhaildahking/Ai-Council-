# Milestone 5 — Durable Council Sessions

**Status:** Backend API and Neon schema are merged and deployed. The current web workspace still uses browser-local history; account UI and cloud sync are not yet connected.

## API

All routes require the server-side Council gateway key and a Neon Managed Better Auth bearer session.

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v1/sessions` | List up to 50 of the user's sessions, newest activity first |
| POST | `/api/v1/sessions` | Create a session |
| GET | `/api/v1/sessions/{id}` | Read one session and its transcript |
| PATCH | `/api/v1/sessions/{id}` | Update title, mode, rounds, status, or transcript |
| DELETE | `/api/v1/sessions/{id}` | Delete one session |

## Data and security boundaries

- `public.council_sessions` references `neon_auth."user"(id)` and has row-level security enabled.
- Every operation is scoped by `auth.user_id()`; the API never accepts a client-supplied owner ID.
- A database trigger assigns `user_id` on insert and preserves it on update, along with the original ID and creation timestamp.
- Supported modes and statuses are constrained in both the API and database.
- Transcripts contain at most 100 messages, each message is limited to 12,000 characters, and the serialized transcript is limited to 256 KB.
- Only `user` and `assistant` message roles are accepted. Client-supplied `system` and `developer` turns are rejected.
- Session endpoints use both network-address and verified-account rate-limit buckets.
- Reads and writes pass the user's Neon JWT to the Data API, which evaluates RLS.
- Every session has an integer `version`. Updates require `expected_version`; the Data API filters on both ID and version, while the database trigger increments the version atomically. A stale edit returns HTTP 409 instead of silently overwriting newer history.

## Remaining work

- Wire Neon sign-in/sign-out into the Next.js workspace.
- Replace or augment the browser-local archive with the session API.
- Add UI conflict handling that lets users refresh or compare a newer server version after HTTP 409.
- Add a user-facing account/session deletion flow and verify session revocation behavior.

The session API stores conversation history only. It does not enable tool execution, public publishing, financial actions, or autonomous writes.
