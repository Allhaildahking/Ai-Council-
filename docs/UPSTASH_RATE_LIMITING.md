# Upstash shared rate limiting

AI Council already supports Upstash Redis over its HTTPS REST API. No Redis package, VPS, or self-hosted service is required.

## Provision the database

1. Create or sign in to an account at https://console.upstash.com/.
2. Create a Redis database.
3. Choose a region close to the Render API service (the API currently runs in Oregon; choose the nearest available US West region).
4. In the database details, copy the **REST URL** and **REST token**. Do not use the native Redis TCP URL or password.

## Configure Render

On the **ai-council-api** service only, add these environment variables:

- `UPSTASH_REDIS_REST_URL`: the database REST URL (must use HTTPS).
- `UPSTASH_REDIS_REST_TOKEN`: the REST token.

Save the changes and allow Render to deploy. Do not add these credentials to the browser/web service, source code, GitHub, or chat.

## Verify activation

- Check the API service deploy completes successfully.
- Send requests through the API and confirm the shared limiter is responding.
- A configured but unavailable Upstash service intentionally causes rate-limited requests to fail closed with HTTP 503. Fix the Upstash connection rather than silently falling back to per-instance limits.
- If both variables are absent, local development continues with the bounded in-process fallback. That fallback is not shared across Render instances.

## How limits are applied

Each protected scope has an IP bucket and, where available, a SHA-256-hashed verified-user bucket. Both minute and hourly windows are checked through one atomic Redis Lua script. A rejected request returns HTTP 429 and a `Retry-After` header.
