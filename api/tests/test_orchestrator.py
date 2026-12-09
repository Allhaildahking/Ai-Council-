import asyncio

from app import orchestrator


def test_each_model_receives_previous_council_replies(monkeypatch):
    observed = []

    async def fake_complete(provider, messages, max_tokens):
        observed.append((provider["name"], list(messages)))
        return f"Reply from {provider['name']}"

    monkeypatch.setattr(orchestrator, "complete", fake_complete)
    providers = [
        {"id": "one", "name": "Model One", "model": "one"},
        {"id": "two", "name": "Model Two", "model": "two"},
    ]

    async def collect():
        return [
            event async for event in orchestrator.run_council(
                prompt="Should we build this?",
                mode="roundtable",
                rounds=1,
                max_tokens=200,
                providers=providers,
            )
        ]

    events = asyncio.run(collect())
    assert [event["type"] for event in events] == [
        "session_started", "message", "message", "session_finished"
    ]
    assert observed[0][0] == "Model One"
    assert observed[1][0] == "Model Two"
    assert any("[Model One]: Reply from Model One" in item["content"] for item in observed[1][1])


def test_synthesis_mode_emits_a_chair_summary(monkeypatch):
    calls = []

    async def fake_complete(provider, messages, max_tokens):
        calls.append((provider["name"], messages))
        return f"Output by {provider['name']}"

    monkeypatch.setattr(orchestrator, "complete", fake_complete)
    providers = [
        {"id": "one", "name": "Model One", "model": "one"},
        {"id": "two", "name": "Model Two", "model": "two"},
    ]

    async def collect():
        return [
            event async for event in orchestrator.run_council(
                prompt="Compare these options",
                mode="synthesis",
                rounds=1,
                max_tokens=200,
                providers=providers,
            )
        ]

    events = asyncio.run(collect())
    synthesis = [event for event in events if event["type"] == "synthesis"]
    assert len(synthesis) == 1
    assert synthesis[0]["model_name"] == "Model Two"
    assert len(calls) == 3
    assert any("[Model One]: Output by Model One" in item["content"] for item in calls[-1][1])
