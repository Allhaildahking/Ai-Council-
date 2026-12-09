import json
import os
from typing import Any

import httpx

DEFAULT_TIMEOUT = httpx.Timeout(45.0, connect=10.0)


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


async def complete(provider: dict[str, Any], messages: list[dict[str, str]], max_tokens: int) -> str:
    url = f"{provider['base_url']}/chat/completions"
    headers = {
        "Authorization": f"Bearer {provider['api_key']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": provider["model"],
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.6,
    }
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("Provider returned no completion choices")
    text = choices[0].get("message", {}).get("content")
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("Provider returned an empty response")
    return text.strip()
