import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import os
import re
from typing import Any

import httpx

DEFAULT_TIMEOUT = httpx.Timeout(75.0, connect=10.0)
MAX_RETRY_AFTER_SECONDS = 30.0


def _retry_delay(response: httpx.Response, attempt: int) -> float | None:
    """Return a bounded delay for retryable responses, or None when retrying is futile."""
    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                try:
                    retry_at = parsedate_to_datetime(retry_after)
                    if retry_at.tzinfo is None:
                        retry_at = retry_at.replace(tzinfo=timezone.utc)
                    delay = (retry_at - datetime.now(timezone.utc)).total_seconds()
                except (TypeError, ValueError, OverflowError):
                    delay = 2.0 * (2 ** attempt)
            if delay < 0:
                delay = 0.0
            # Don't retry before a provider's longer cooldown has elapsed.
            if delay > MAX_RETRY_AFTER_SECONDS:
                return None
            return delay
        return min(2.0 * (2 ** attempt), 8.0)
    if response.status_code >= 500:
        return min(1.25 * (2 ** attempt), 5.0)
    return None


def configured_providers() -> list[dict[str, Any]]:
    raw = os.getenv("COUNCIL_PROVIDERS", "[]")
    try:
        entries = json.loads(raw)
    except json.JSONDecodeError:
        return []
    ready = []
    if not isinstance(entries, list):
        return ready
    for index, item in enumerate(entries):
        if not isinstance(item, dict):
            continue
        key = os.getenv(str(item.get("api_key_env", "")), "")
        base_url = str(item.get("base_url", "")).strip()
        # Expand only explicit ${NAME} placeholders from the API environment.
        # Skip the provider if any required account setting is missing.
        placeholders = re.findall(r"\$\{([A-Z][A-Z0-9_]*)\}", base_url)
        if any(not os.getenv(name) for name in placeholders):
            continue
        base_url = re.sub(
            r"\$\{([A-Z][A-Z0-9_]*)\}",
            lambda match: os.getenv(match.group(1), ""),
            base_url,
        ).rstrip("/")
        model = str(item.get("model", "")).strip()
        name = str(item.get("name", item.get("id", f"Model {index + 1}")))
        # Gemma's free route was repeatedly rate-limited. Particle-1's free
        # listing is valid, but its endpoint has returned HTTP 404 in this
        # deployment. Use OpenRouter's global free-model router instead; it
        # selects an eligible free chat model and avoids claiming a fixed model
        # identity when the actual model is selected dynamically.
        if "gemma" in model.lower() or "gemma" in name.lower():
            model = "openrouter/free"
            name = "OpenRouter Free Router"
        if key and base_url and model:
            ready.append({
                "id": str(item.get("id", f"model-{index + 1}")),
                "name": name,
                "base_url": base_url,
                "api_key": key,
                "model": model,
            })
    return ready


def _visible_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                value = item.get("text")
                if isinstance(value, str) and value.strip():
                    parts.append(value.strip())
        return "\n".join(parts).strip()
    return ""


async def complete(provider: dict[str, Any], messages: list[dict[str, str]], max_tokens: int) -> str:
    url = f"{provider['base_url']}/chat/completions"
    is_openrouter = "openrouter.ai" in provider["base_url"]
    model = provider["model"]
    request_tokens = max_tokens
    if model == "recursive/flint-v1.1:free":
        # Flint consumes internal reasoning tokens; reserve headroom while
        # its system prompt keeps the visible answer concise.
        request_tokens = max(max_tokens, 6000)
    headers = {
        "Authorization": f"Bearer {provider['api_key']}",
        "Content-Type": "application/json",
    }
    if is_openrouter:
        headers["HTTP-Referer"] = "https://ai-council-web-a46k.onrender.com"
        headers["X-Title"] = "AI Council"
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": request_tokens,
        "temperature": 0.5,
    }
    if is_openrouter:
        payload["provider"] = {"allow_fallbacks": True}
    if model in ("meta/muse-ember-1.1:free", "openrouter/free"):
        payload["reasoning"] = {"effort": "minimal", "exclude": True}
    elif model == "openai/gpt-oss-20b" and not is_openrouter:
        # Groq documents low effort for GPT-OSS; hide internal reasoning and
        # reserve the completion budget for the answer users can actually read.
        payload["reasoning_effort"] = "low"
        payload["include_reasoning"] = False

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        async def send(request_payload: dict[str, Any]) -> httpx.Response:
            response = None
            for attempt in range(3):
                response = await client.post(url, headers=headers, json=request_payload)
                if response.status_code == 429 or response.status_code >= 500:
                    delay = _retry_delay(response, attempt)
                    if delay is not None and attempt < 2:
                        await asyncio.sleep(delay)
                        continue
                break
            if response is None:
                raise RuntimeError("Provider returned no HTTP response")
            if response.is_error:
                if response.status_code == 429:
                    try:
                        error_body = response.json().get("error") or {}
                    except (ValueError, TypeError):
                        error_body = {}
                    metadata = error_body.get("metadata") or {}
                    remaining = response.headers.get("X-RateLimit-Remaining")
                    reset = response.headers.get("X-RateLimit-Reset")
                    provider_code = metadata.get("provider_code")
                    if remaining == "0":
                        detail = "OpenRouter free-tier request quota is exhausted"
                        if reset:
                            detail += f" (reset timestamp: {reset})"
                    else:
                        detail = "Provider rate-limited or temporarily out of capacity"
                        if provider_code:
                            detail += f" ({provider_code})"
                        retry_after = response.headers.get("Retry-After")
                        if retry_after:
                            detail += f"; retry after {retry_after}"
                    raise RuntimeError(detail)
                raise RuntimeError(f"Provider HTTP {response.status_code}; provider unavailable")
            return response

        response = await send(payload)
        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("Provider returned no completion choices")
        choice = choices[0]
        message = choice.get("message") or {}
        content = _visible_text(message.get("content"))

        # Reasoning tokens share the completion cap on many providers. A model
        # that spends the whole cap thinking can return finish_reason=length
        # with no answer. Retry that one case once with a larger, bounded cap.
        if not content and choice.get("finish_reason") == "length":
            retry_payload = dict(payload)
            retry_payload["max_tokens"] = min(max(request_tokens * 3, 1200), 2400)
            response = await send(retry_payload)
            data = response.json()
            choices = data.get("choices") or []
            choice = choices[0] if choices else {}
            message = choice.get("message") or {}
            content = _visible_text(message.get("content"))

    if not content:
        finish_reason = choice.get("finish_reason", "unknown")
        message_fields = ",".join(sorted(message.keys())) or "none"
        usage = data.get("usage") or {}
        completion_tokens = usage.get("completion_tokens", "unknown")
        reasoning_tokens = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", "unknown")
        raise RuntimeError(
            "Provider returned no user-visible text "
            f"(finish_reason={finish_reason}, message_fields={message_fields}, "
            f"completion_tokens={completion_tokens}, reasoning_tokens={reasoning_tokens})"
        )
    # Flint's reasoning budget is intentionally larger than its visible answer budget.
    # Clamp rendered text so every provider stays close to the same user-facing limit.
    visible_limit = 1680  # conservative ~420-token character budget
    if len(content) > visible_limit:
        clipped = content[:visible_limit]
        boundary = max(clipped.rfind(". "), clipped.rfind("? "), clipped.rfind("! "))
        if boundary >= int(visible_limit * 0.65):
            clipped = clipped[:boundary + 1]
        else:
            clipped = clipped.rsplit(" ", 1)[0].rstrip()
        content = clipped + "…"
    return content
