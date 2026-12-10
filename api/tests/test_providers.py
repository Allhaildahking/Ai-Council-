import asyncio

import httpx

from app import providers
from app.providers import _retry_delay, _visible_text


def test_visible_text_accepts_plain_string():
    assert _visible_text("  Council answer  ") == "Council answer"


def test_visible_text_accepts_openai_text_blocks():
    assert _visible_text([
        {"type": "text", "text": "First paragraph"},
        {"type": "text", "text": "Second paragraph"},
    ]) == "First paragraph\nSecond paragraph"


def test_visible_text_ignores_non_text_blocks():
    assert _visible_text([
        {"type": "image_url", "image_url": {"url": "https://example.com/image.png"}},
        {"type": "text", "text": "Visible answer"},
    ]) == "Visible answer"


def test_visible_text_handles_empty_content():
    assert _visible_text(None) == ""


def test_rate_limit_retry_respects_retry_after_header():
    response = httpx.Response(429, headers={"Retry-After": "4"})
    assert _retry_delay(response, 0) == 4.0


def test_rate_limit_retry_does_not_retry_before_long_cooldown():
    response = httpx.Response(429, headers={"Retry-After": "45"})
    assert _retry_delay(response, 0) is None


def test_rate_limit_retry_uses_bounded_backoff_without_header():
    response = httpx.Response(429)
    assert _retry_delay(response, 0) == 2.0
    assert _retry_delay(response, 1) == 4.0


def test_server_error_retry_uses_short_backoff():
    response = httpx.Response(503)
    assert _retry_delay(response, 0) == 1.25
    assert _retry_delay(response, 1) == 2.5


def test_non_retryable_response_returns_no_delay():
    response = httpx.Response(400)
    assert _retry_delay(response, 0) is None


def test_complete_retries_only_the_rate_limited_provider(monkeypatch):
    replies = [
        httpx.Response(429, headers={"Retry-After": "0"}),
        httpx.Response(200, json={
            "choices": [{"message": {"content": "Recovered answer."}, "finish_reason": "stop"}]
        }),
    ]
    calls = []

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return None

        async def post(self, url, headers, json):
            calls.append(url)
            return replies.pop(0)

    async def no_wait(_delay):
        return None

    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda timeout: FakeClient())
    monkeypatch.setattr(providers.asyncio, "sleep", no_wait)

    result = asyncio.run(providers.complete(
        {
            "id": "limited",
            "name": "Limited provider",
            "base_url": "https://provider.example/v1",
            "api_key": "test-key",
            "model": "test-model",
        },
        [{"role": "user", "content": "Test"}],
        420,
    ))

    assert result == "Recovered answer."
    assert len(calls) == 2

def test_gemma_provider_is_routed_to_openrouter_free_router(monkeypatch):
    monkeypatch.setenv("COUNCIL_PROVIDERS", '[{"id":"gemma","name":"Gemma 4 31B via OpenRouter","base_url":"https://openrouter.ai/api/v1","api_key_env":"OPENROUTER_API_KEY","model":"google/gemma-4-31b-it:free"}]')
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    configured = providers.configured_providers()

    assert len(configured) == 1
    assert configured[0]["model"] == "openrouter/free"
    assert configured[0]["name"] == "OpenRouter Free Router"




def test_gpt_oss_uses_low_reasoning_effort_and_hides_reasoning(monkeypatch):
    captured = {}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return None

        async def post(self, url, headers, json):
            captured.update(json)
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "A visible answer."}, "finish_reason": "stop"}]
            })

    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda timeout: FakeClient())
    result = asyncio.run(providers.complete(
        {
            "id": "gpt",
            "name": "GPT OSS 20B",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": "test-key",
            "model": "openai/gpt-oss-20b",
        },
        [{"role": "user", "content": "Test"}],
        420,
    ))

    assert result == "A visible answer."
    assert captured["reasoning_effort"] == "low"
    assert captured["include_reasoning"] is False


def test_reasoning_only_length_response_retries_with_larger_budget(monkeypatch):
    payloads = []

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return None

        async def post(self, url, headers, json):
            payloads.append(dict(json))
            if len(payloads) == 1:
                return httpx.Response(200, json={
                    "choices": [{
                        "message": {"content": "", "reasoning": "internal"},
                        "finish_reason": "length",
                    }],
                    "usage": {
                        "completion_tokens": 420,
                        "completion_tokens_details": {"reasoning_tokens": 420},
                    },
                })
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "Recovered visible answer."}, "finish_reason": "stop"}]
            })

    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda timeout: FakeClient())
    result = asyncio.run(providers.complete(
        {
            "id": "router",
            "name": "OpenRouter Free Router",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key": "test-key",
            "model": "openrouter/free",
        },
        [{"role": "user", "content": "Test"}],
        420,
    ))

    assert result == "Recovered visible answer."
    assert len(payloads) == 2
    assert payloads[0]["max_tokens"] == 420
    assert payloads[1]["max_tokens"] == 1260



def test_openrouter_free_router_caps_reasoning_and_allows_provider_fallbacks(monkeypatch):
    captured = {}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return None

        async def post(self, url, headers, json):
            captured.update(json)
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "Visible answer."}, "finish_reason": "stop"}]
            })

    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda timeout: FakeClient())
    result = asyncio.run(providers.complete(
        {
            "id": "router",
            "name": "OpenRouter Free Router",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key": "test-key",
            "model": "openrouter/free",
        },
        [{"role": "user", "content": "Test"}],
        420,
    ))

    assert result == "Visible answer."
    assert captured["reasoning"] == {"effort": "minimal", "exclude": True}
    assert captured["provider"] == {"allow_fallbacks": True}
