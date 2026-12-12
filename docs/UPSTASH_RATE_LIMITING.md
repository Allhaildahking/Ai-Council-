# Upstash shared rate limiting

AI Council uses Upstash Redis through its HTTPS REST API. No Redis package, VPS, or self-hosted service is required.

## Current production configuration

- Render API service: `ai-council-api`, Frankfurt.
- Render web service: `ai-council-web`, Frankfurt.
- Upstash database: `aicouncilredis`, primary region `eu-central-1`, free plan.
- The API service has `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` configured. Values must remain server-side and must never be committed or pasted into chat.
- The API service currently runs one instance on Render's free plan. Shared Redis state is implemented, but a live two-instance Render test has not yet been possible.

## Configure Render

On the `ai-council-api` service only, set:

- `UPSTASH_REDIS_REST_URL`: the database REST URL (HTTPS).
- `UPSTASH_REDIS_REST_TOKEN`: the REST token.

Save the changes and allow Render to deploy. Do not add these credentials to the browser/web service, source code, GitHub, or chat.

## Production verification (2026-12-12)

The production smoke test sent seven requests through `https://ai-council-web-a46k.onrender.com/api/v1/council`, using an empty active-provider selection so the test could reach the limiter without invoking model providers:

- Requests 1–6 passed the Council rate-limit check and returned the expected `503 No providers configured` response after the limiter.
- Request 7 was rejected with `429 Request rate limit reached`.
- Redis then contained two keys under `ai-council:ratelimit:council:ip:*`: one for the 60-second window and one for the 3,600-second window.

This confirms production requests are counted in Redis and the production quota is enforced. The API currently allows six Council requests per minute and 30 per hour per client IP.

A separate two-client test used the same Redis sliding-window Lua logic and the same one-request test key. The first client was admitted; the second client was rejected. This confirms Redis state is shared between independent clients. It does not replace a live test across two separate Render API instances. Render currently runs one API instance.

## Failure handling

- When both Redis variables are configured, a Redis REST error, timeout, malformed response, partial configuration, or non-HTTPS URL fails closed with HTTP 503. The API does not silently fall back to per-process counters.
- When both variables are absent, local development uses the bounded in-process limiter. This fallback is not shared between workers or instances and is not suitable for production scaling.
- Quota exhaustion returns HTTP 429 with a `Retry-After` header.
- The automated API suite includes a simulated Upstash outage test that asserts HTTP 503. The live production database was not taken offline for this audit.

## How limits are applied

Each protected scope has an IP bucket and, where available, a SHA-256-hashed verified-user bucket. Both minute and hourly windows are checked through one atomic Redis Lua script. A rejected request returns HTTP 429 and a `Retry-After` header.

## Re-run the checks

```bash
cd api
python -m pytest -q
```

For a production smoke test, send requests through the web proxy rather than calling the API directly, because the proxy supplies the private gateway credential. Use a test prompt with no active providers to avoid model-provider usage, then inspect Redis keys matching `ai-council:ratelimit:*`. Do not intentionally disable production Redis to test outage handling; use the automated failure-injection test.
