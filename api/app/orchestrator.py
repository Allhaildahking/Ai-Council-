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
        base += " Give your independent view first; explicitly identify agreements and unresolved disagreements."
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
                yield {
                    "type": "provider_error",
                    "model_id": provider["id"],
                    "model_name": provider["name"],
                    "error": str(exc)[:300],
                }

    if mode == "synthesis":
        chair = providers[-1]
        synthesis_messages = [
            {
                "role": "system",
                "content": (
                    f"You are the Council Chair, powered by {chair['name']}. "
                    "Synthesize the full discussion. Separate strong consensus, "
                    "important disagreements, evidence gaps, and a practical conclusion. "
                    "Do not invent agreement or facts. Keep minority views visible."
                ),
            },
            *transcript,
            {
                "role": "user",
                "content": (
                    "Produce the final council synthesis now. Use clear headings: "
                    "Consensus, Disagreements, Open Questions, Recommendation."
                ),
            },
        ]
        try:
            content = await complete(chair, synthesis_messages, max_tokens)
            yield {
                "type": "synthesis",
                "model_id": chair["id"],
                "model_name": chair["name"],
                "content": content,
            }
        except Exception as exc:
            yield {
                "type": "provider_error",
                "model_id": chair["id"],
                "model_name": chair["name"],
                "error": f"Synthesis failed: {str(exc)[:250]}",
            }
    yield {"type": "session_finished"}
