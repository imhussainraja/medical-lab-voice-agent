from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest

from cll_bot.apps import text_api
from cll_bot.core.models import ControlEvent, TurnResult


class FakeConversation:
    """Answers like a conversation and tells its listeners about each turn."""

    def __init__(self) -> None:
        self.listeners = []
        self.ended: list[str] = []

    async def start_call(self, call_id: str, caller_number: str | None) -> TurnResult:
        self._tell(call_id, "bot", {"text": "Assalam o Alaikum", "caller": caller_number})
        return TurnResult("Assalam o Alaikum")

    async def handle_turn(self, call_id: str, text: str) -> TurnResult:
        self._tell(call_id, "caller", {"text": text})
        events = [ControlEvent("hangup")] if text == "allah hafiz" else []
        return TurnResult(f"heard: {text}", events=events)

    async def end_call(self, call_id: str) -> None:
        self.ended.append(call_id)

    def _tell(self, call_id: str, event: str, details: dict) -> None:
        for listener in self.listeners:
            listener(call_id, event, details)

    async def close(self) -> None:
        pass


@pytest.fixture
async def client() -> AsyncIterator[tuple[httpx.AsyncClient, FakeConversation]]:
    conversation, calls = FakeConversation(), text_api.Calls()
    conversation.listeners.append(calls.listen)
    text_api.app.state.calls, text_api.app.state.conversation = calls, conversation
    transport = httpx.ASGITransport(app=text_api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http, conversation


async def test_a_call_returns_replies_with_each_turns_events(client):
    http, _ = client

    started = (await http.post("/api/calls", json={"caller": " 03001234567 "})).json()
    turn = (await http.post(f"/api/calls/{started['call_id']}/turns", json={"text": " kal "})).json()

    assert started["reply"] == "Assalam o Alaikum"
    assert started["trace"][0]["caller"] == "03001234567"
    assert turn["reply"] == "heard: kal"
    assert [e["event"] for e in turn["trace"]] == ["caller"]  # only this turn's events
    assert turn["events"] == []


async def test_control_events_reach_the_screen_and_ending_forgets_the_call(client):
    http, conversation = client
    call_id = (await http.post("/api/calls", json={})).json()["call_id"]

    turn = (await http.post(f"/api/calls/{call_id}/turns", json={"text": "allah hafiz"})).json()
    await http.delete(f"/api/calls/{call_id}")

    assert turn["events"] == [{"kind": "hangup", "payload": {}}]
    assert conversation.ended == [call_id]
    assert (await http.post(f"/api/calls/{call_id}/turns", json={"text": "hello"})).status_code == 404


async def test_the_page_is_served(client):
    http, _ = client

    response = await http.get("/")

    assert response.status_code == 200 and "Event stream" in response.text


async def test_pages_and_their_script_are_never_used_from_an_old_cache(client):
    http, _ = client

    script = await http.get("/static/common.js")

    assert script.status_code == 200 and script.headers["cache-control"] == "no-cache"
    assert "lastBot" in script.text
