from collections.abc import AsyncIterator
from typing import Any

from app.providers import complete


def _system_prompt(mode: str, speaker: str) -> str:
    base = (
        f"You are {speaker}, one independent member of an AI Council. "
        "Answer the user's question directly. You can respectfully challenge prior "
        "council members when you identify a concrete flaw. Do not claim to be another model. "
        "Distinguish facts, assumptions, and uncertainty."
    )
    if mode == "debate":
        base += " Act as a rigorous but fair debater: identify the strongest counterargument."
    elif mode == "synthesis":
        base += " Focus on reconciling valid points and preserving unresolved disagreement."
    else:
        base += " Contribute your independent perspective before seeking agreement."
    return base


async def run_council(
    prompt: str,
    mode: str,
    rounds: int,
    max_tokens: int,
    providers: list[dict[str, Any]],
) -> AsyncIterator[dict[str, Any]]:
    transcript: list[dict[str, str]] = [{"role": "user", "content": prompt}]
    yield {"type": "session_started", "mode": mode, "models": [p["name"] for p in providers]}
    for round_number in range(1, rounds + 1):
        for provider in providers:
            messages = [{"role": "system", "content": _system_prompt(mode, provider["name"])}]
            messages.extend(transcript)
            try:
                content = await complete(provider, messages, max_tokens)
                transcript.append({
                    "role": "assistant",
                    "content": f"[{provider['name']}]: {content}",
                })
                yield {
                    "type": "message",
                    "round": round_number,
                    "model_id": provider["id"],
                    "model_name": provider["name"],
                    "content": content,
                }
            except Exception as exc:
                # Do not stop the entire council when one provider is unavailable.
                yield {
                    "type": "provider_error",
                    "model_id": provider["id"],
                    "model_name": provider["name"],
                    "error": str(exc)[:300],
                }
    yield {"type": "session_finished"}
