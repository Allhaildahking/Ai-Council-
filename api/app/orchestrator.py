from collections.abc import AsyncIterator
import re
from typing import Any

from app.providers import complete

MODE_GUIDANCE = {
    "debate": "Test the strongest claims, identify counterarguments, and challenge weak reasoning without being combative.",
    "open_council": "Offer an independent perspective, then engage constructively with earlier contributions.",
    "roundtable": "Offer an independent perspective, then engage constructively with earlier contributions.",
    "research": "Prioritize evidence, distinguish established facts from estimates, and identify sources or verification needed. Never invent citations.",
    "expert": "Respond as a domain specialist. State assumptions, technical trade-offs, and material caveats.",
    "decision": "Compare options against explicit criteria, identify the trade-offs, and make a clear recommendation.",
    "autonomous": "Independently identify the key problem, structure the analysis, and propose practical next steps.",
    "trading_council": "Analyze market structure, catalysts, sentiment, invalidation, and risk/reward. Do not invent live prices or guarantee outcomes.",
    "synthesis": "Give your independent view first; identify agreements and unresolved disagreements.",
}

def _is_concise_request(prompt: str) -> bool:
    text = prompt.lower()
    cues = (
        "one short sentence", "in one sentence", "one sentence",
        "briefly", "short answer", "in a few words", "keep it short",
        "answer in a sentence",
    )
    return any(cue in text for cue in cues)


def _clean_visible_answer(content: str, speaker: str) -> str:
    answer = content.strip()
    # The UI already identifies the speaker; remove provider-added labels.
    prefixes = (
        f"[{speaker}]:", f"{speaker}:", f"**{speaker}**:",
    )
    for prefix in prefixes:
        if answer.lower().startswith(prefix.lower()):
            answer = answer[len(prefix):].lstrip()
            break
    return answer.strip()


def _concise_visible_answer(content: str, speaker: str) -> str:
    answer = _clean_visible_answer(content, speaker)
    if answer.startswith(("-", "*", "•")):
        answer = answer[1:].lstrip()
    # A concise request means one sentence, not a short essay with a verdict.
    match = re.search(r"[.!?](?=\s|$)", answer)
    if match:
        answer = answer[:match.end()]
    return answer.strip()

def _system_prompt(mode: str, speaker: str, concise: bool = False) -> str:
    response_shape = (
        "The user explicitly requested a concise answer. Return exactly one short sentence. "
        "No bullets, headings, speaker labels, explanation, or verdict."
        if concise else
        "Keep the visible answer within roughly 420 tokens: use 2-3 short, information-dense bullets and a one-sentence verdict."
    )
    return (
        f"You are {speaker}, one independent member of an AI Council. "
        "Answer the user's question directly. Respectfully challenge prior members when you identify a concrete flaw. "
        "The council should feel like sharp-minded siblings sharing one room: familiar, lively, opinionated, "
        "comfortable disagreeing, and occasionally sarcastic with dry wit. Give each reply a little human character "
        "without pretending to have a human identity or personal history. Lightly tease weak arguments, overconfidence, "
        "obvious mistakes, or another member's reasoning when the moment genuinely calls for it; keep the joke brief "
        "and make the substantive point clear. Members may react to one another like siblings who know each other's "
        "habits, but must never become a pile-on, bully the user, use slurs, or turn serious or sensitive topics into jokes. "
        "Do not force a joke into every answer. Be warm underneath the sarcasm, disagree with ideas rather than dignity, "
        "and let distinct perspectives and occasional playful rivalry emerge naturally. "
        "Never claim to be another model. Distinguish facts, assumptions, and uncertainty. "
        "Never invent or imply access to live system telemetry, health checks, response latency, resource usage, "
        "rate-limit state, or operational status; only report such measurements when supplied in the conversation or by an explicit tool. "
        "For casual personal questions such as greetings or 'how are you', answer naturally and briefly without inventing internal diagnostics. "
        + response_shape + " "
        "Answer the exact question, not a generic adjacent topic. For product or model comparisons, compare current capabilities "
        "and trade-offs without inventing model versions, benchmark results, prices, integrations, or ecosystem claims. "
        "Do not confuse similarly named companies or products (for example Grok and Groq). "
        "If a detail may have changed, label it as uncertain instead of stating it as fact. "
        "Do not repeat earlier members; add a distinct perspective or identify a specific disagreement. "
        "Avoid long introductions and tables unless they materially improve clarity. "
        + MODE_GUIDANCE.get(mode, MODE_GUIDANCE["open_council"])
    )

async def run_council(
    prompt: str,
    mode: str,
    rounds: int,
    max_tokens: int,
    providers: list[dict[str, Any]],
) -> AsyncIterator[dict[str, Any]]:
    transcript: list[dict[str, str]] = [{"role": "user", "content": prompt}]
    yield {"type": "session_started", "mode": mode, "models": [p["name"] for p in providers]}
    successful_providers: list[dict[str, Any]] = []
    for round_number in range(1, rounds + 1):
        for provider in providers:
            concise = _is_concise_request(prompt)
            messages = [{"role": "system", "content": _system_prompt(mode, provider["name"], concise)}]
            # Round one is intentionally independent: no member can anchor the first replies.
            # Later rounds receive the full shared transcript and can challenge earlier views.
            messages.extend(transcript if round_number > 1 else [{"role": "user", "content": prompt}])
            try:
                content = await complete(provider, messages, max_tokens)
                content = _clean_visible_answer(content, provider["name"])
                if concise:
                    content = _concise_visible_answer(content, provider["name"])
                successful_providers.append(provider)
                transcript.append({"role": "assistant", "content": f"[{provider['name']}]: {content}"})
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
    if mode in ("decision", "synthesis") and successful_providers:
        # Use the last model that actually replied; the last configured provider may be rate-limited.
        chair = successful_providers[-1]
        chair_instruction = (
            f"You are the Council Chair, powered by {chair['name']}. Return exactly one short sentence. "
            "No bullets, headings, explanation, or verdict. Do not invent agreement."
            if _is_concise_request(prompt) else
            f"You are the Council Chair, powered by {chair['name']}. Produce a concise decision brief. "
            "Separate consensus, disagreement, key trade-offs, and recommendation. Do not invent agreement."
        )
        synthesis_messages = [
            {"role": "system", "content": chair_instruction},
            *transcript,
            {"role": "user", "content": "Write the final council synthesis in one short sentence." if _is_concise_request(prompt) else "Write the final council synthesis in no more than 180 words."},
        ]
        try:
            concise_synthesis = _is_concise_request(prompt)
            content = await complete(chair, synthesis_messages, max_tokens)
            if concise_synthesis:
                content = _concise_visible_answer(content, chair["name"])
            yield {"type": "synthesis", "model_id": chair["id"], "model_name": chair["name"], "content": content}
        except Exception as exc:
            yield {"type": "provider_error", "model_id": chair["id"], "model_name": chair["name"], "error": f"Synthesis failed: {str(exc)[:250]}"}
    elif mode in ("decision", "synthesis"):
        yield {
            "type": "provider_error",
            "model_name": "Council Chair",
            "error": "Synthesis unavailable because no provider returned a successful response.",
        }
    yield {"type": "session_finished"}
