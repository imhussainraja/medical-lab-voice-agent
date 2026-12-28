"""CallFeed adapters (memory; the Postgres payload limit) and the live call screen's server side."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from cll_bot.adapters.memory.call_feed import MemoryCallFeed
from cll_bot.adapters.postgres.call_feed import PAYLOAD_LIMIT, fitted
from cll_bot.apps import text_api
from cll_bot.apps.live_calls import LiveCalls, follow
from cll_bot.core.errors import EndpointError


async def next_event(events) -> dict:
    return await asyncio.wait_for(anext(events), 1)


async def test_memory_feed_hands_each_event_to_subscribers_without_the_private_list():
    feed = MemoryCallFeed()
    events = feed.subscribe()
    waiting = asyncio.ensure_future(next_event(events))
    await asyncio.sleep(0)  # the subscriber is listening

    feed.record("call-1", "caller", {"text": "kal", "private": ["Test Caller"]})

    event = await waiting
    assert (event["call_id"], event["event"], event["text"]) == ("call-1", "caller", "kal")
    assert "private" not in event and "at" in event
    await events.aclose()


def test_a_large_event_leaves_out_its_largest_details_to_fit_a_notification():
    line = {
        "call_id": "call-1",
        "event": "bot",
        "at": "now",
        "text": "ہیلو " * 300,
        "slots": {"x": "y" * 9000},
    }

    payload = fitted(line)

    assert len(payload.encode()) <= PAYLOAD_LIMIT
    sent = json.loads(payload)
    assert sent["left_out"] == ["slots"] and sent["text"] == line["text"]


def test_live_calls_keeps_the_last_calls_for_a_page_opened_later():
    calls = LiveCalls(keep=2)
    for call_id in ("call-1", "call-2", "call-3"):
        calls.add({"call_id": call_id, "event": "start"})

    backlog, page = calls.open()
    calls.add({"call_id": "call-3", "event": "caller", "text": "kal"})

    assert [e["call_id"] for e in backlog] == ["call-2", "call-3"]  # call-1 dropped
    assert page.get_nowait()["text"] == "kal"


class FlakyFeed(MemoryCallFeed):
    """Fails on the first subscription, then works."""

    def __init__(self) -> None:
        super().__init__()
        self.tries = 0
        self.listening = asyncio.Event()

    async def subscribe(self):
        self.tries += 1
        if self.tries == 1:
            raise EndpointError("Postgres call feed: ConnectionRefusedError")
        events = super().subscribe()
        waiting = asyncio.ensure_future(anext(events))
        await asyncio.sleep(0)  # subscribed
        self.listening.set()
        yield await waiting
        async for event in events:
            yield event


class WatchedCalls(LiveCalls):
    def __init__(self) -> None:
        super().__init__()
        self.added = asyncio.Event()

    def add(self, event: dict) -> None:
        super().add(event)
        self.added.set()


async def test_the_screen_listens_again_after_the_feed_fails():
    feed, calls = FlakyFeed(), WatchedCalls()
    following = asyncio.create_task(follow(feed, calls, retry_s=0))
    await asyncio.wait_for(feed.listening.wait(), 1)

    feed.record("call-1", "start", {"caller": None})
    await asyncio.wait_for(calls.added.wait(), 1)

    following.cancel()
    assert [e["event"] for e in calls.open()[0]] == ["start"]


@pytest.mark.parametrize(
    ("path", "says"), [("/live", "Live calls"), ("/", "chat test"), ("/static/common.js", "showEvent")]
)
async def test_the_pages_and_their_shared_script_are_served(path: str, says: str):
    transport = httpx.ASGITransport(app=text_api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        response = await http.get(path)

    assert response.status_code == 200 and says in response.text
