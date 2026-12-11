# GitHub public read adapter

The first GitHub adapter is deliberately **public-repository read-only**. It adds two MCP tools:

- `github.public_repo.get`: read a bounded metadata view of a public repository.
- `github.public_repo.read_file`: read one UTF-8 text file up to 64 KiB from a public repository.

## Security boundary

- No GitHub credential is accepted, stored, logged, or returned.
- The adapter uses a fixed `https://api.github.com` origin and does not follow redirects.
- Owner, repository, path, and ref are validated; path traversal and arbitrary URL input are rejected.
- Requests have an eight-second timeout and normalized error handling.
- File reads are capped at 64 KiB and reject binary/non-UTF-8 content.
- No create, update, delete, branch, issue, pull-request, workflow, or deployment action is exposed.

## Private repositories and account linking

This is not yet a GitHub account connection. The current prototype has no user accounts or durable database. Private repository access must wait until AI Council has a real user identity system, OAuth state/PKCE validation, encrypted per-user token storage, revocation, and tenant-isolation tests. Do not work around this boundary by placing a personal access token in environment variables or browser storage.

## Testing

The adapter tests mock GitHub responses and cover metadata minimization, URL/path validation, file-size limits, binary rejection, and rate-limit/server errors. MCP tests verify that only the two read tools are advertised and that unknown arguments (including credentials) are rejected.
