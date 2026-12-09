import json
import os
from typing import Any

import httpx

DEFAULT_TIMEOUT = httpx.Timeout(75.0, connect=10.0)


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
        base_url = str(item.get("base_url", "")).rstrip("/")
        model = str(item.get("model", "")).strip()
        if key and base_url and model:
            ready.append({
                "id": str(item.get("id", f"model-{index + 1}")),
                "name": str(item.get("name", item.get("id", f"Model {index + 1}"))),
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
    request_tokens = max(max_tokens, 2500) if is_openrouter else max_tokens
    if model == "recursive/flint-v1.1:free":
        # Flint is reasoning-capable; exclude internal reasoning and reserve a
        # larger generation budget so the visible answer is not truncated.
        request_tokens = max(max_tokens, 4000)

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
        "temperature": 0.6,
    }
    if model == "meta/muse-ember-1.1:free":
        payload["reasoning"] = {"effort": "minimal", "exclude": True}
    # Flint's own OpenRouter example uses the standard chat-completions
    # payload without a reasoning override. Omit that field for compatibility.

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        response = await client.post(url, headers=headers, json=payload)
        if response.is_error:
            # Preserve OpenRouter's structured error body; httpx's default
            # exception only reports the status and hides the useful cause.
            detail = response.text[:1200]
            raise RuntimeError(
                f"Provider HTTP {response.status_code}: {detail}"
            )
        data = response.json()

    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("Provider returned no completion choices")
    choice = choices[0]
    message = choice.get("message") or {}
    content = _visible_text(message.get("content"))
    if not content:
        finish_reason = choice.get("finish_reason", "unknown")
        message_fields = ",".join(sorted(message.keys())) or "none"
        usage = data.get("usage") or {}
        completion_tokens = usage.get("completion_tokens", "unknown")
        reasoning_tokens = (usage.get("completion_tokens_details") or {}).get(
            "reasoning_tokens", "unknown"
        )
        raise RuntimeError(
            "Provider returned no user-visible text "
            f"(finish_reason={finish_reason}, message_fields={message_fields}, "
            f"completion_tokens={completion_tokens}, reasoning_tokens={reasoning_tokens})"
        )
    return content
