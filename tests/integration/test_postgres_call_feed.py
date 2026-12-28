"""PostgresCallFeed through the real database: what one feed records, another feed hears."""

from __future__ import annotations

import asyncio
import uuid

from cll_bot.adapters.postgres.call_feed import CallFeedConfig, PostgresCallFeed
from cll_bot.adapters.postgres.database import Database, DatabaseConfig


async def test_an_event_recorded_by_one_process_reaches_a_listening_screen(database: Database):
    config = CallFeedConfig(channel=f"pytest_{uuid.uuid4().hex[:12]}")  # no other test's events
    worker = PostgresCallFeed(Database(DatabaseConfig(pool_max_size=1)), config)
    screen = PostgresCallFeed(database, config)
    events = screen.subscribe()
    first = asyncio.ensure_future(anext(events))
    await asyncio.sleep(0.3)  # the screen is listening

    worker.record("call-1", "caller", {"text": "مجھے CBC کروانا ہے", "private": ["Test Caller"]})
    worker.record("call-1", "bot", {"text": "جی"})
    heard = [await asyncio.wait_for(first, 5), await asyncio.wait_for(anext(events), 5)]

    assert [(e["event"], e["text"]) for e in heard] == [("caller", "مجھے CBC کروانا ہے"), ("bot", "جی")]
    assert "private" not in heard[0]
    await events.aclose()
    await worker.close()
