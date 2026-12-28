"""Live call screen: every call, phone or text, shown as it happens (http://127.0.0.1:8090/live).

The conversation publishes each event to the CallFeed port (the voice worker from its own process); this
server listens, keeps the events of the last LIVE_KEEP_CALLS calls in memory for a page opened
later, and streams them to every open page (server-sent events). Events are not masked, so the
server binds to this machine only (CHAT_UI_HOST), as the chat screen does.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import OrderedDict
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, StreamingResponse

from cll_bot.core.errors import EndpointError
from cll_bot.core.ports.call_feed import CallFeed

logger = logging.getLogger(__name__)

UI = Path(__file__).with_name("chat_ui")  # the pages and their shared style and script
Event = dict[str, Any]
KEEP_ALIVE_S = 15.0  # a comment line this often keeps idle connections open
RETRY_S = 3.0  # wait before listening again after the feed fails

router = APIRouter()


class LiveCalls:
    """The events of the last `keep` calls, in memory only, handed to every open page."""

    def __init__(self, keep: int = 10) -> None:
        self._keep = keep
        self._calls: OrderedDict[str, list[Event]] = OrderedDict()  # oldest call first
        self._pages: set[asyncio.Queue[Event]] = set()

    def add(self, event: Event) -> None:
        self._calls.setdefault(event["call_id"], []).append(event)
        while len(self._calls) > self._keep:
            self._calls.popitem(last=False)
        for page in self._pages:
            page.put_nowait(event)

    def open(self) -> tuple[list[Event], asyncio.Queue[Event]]:
        """What happened so far, and a queue of what happens next, for a page that opens now."""
        page: asyncio.Queue[Event] = asyncio.Queue()
        self._pages.add(page)
        return [event for events in self._calls.values() for event in events], page

    def close(self, page: asyncio.Queue[Event]) -> None:
        self._pages.discard(page)


async def follow(feed: CallFeed, calls: LiveCalls, retry_s: float = RETRY_S) -> None:
    """Hand every event of the feed to `calls`, listening again whenever the feed fails."""
    while True:
        try:
            async for event in feed.subscribe():
                calls.add(event)
        except EndpointError as e:
            logger.warning("live call feed failed, listening again", extra={"reason": str(e)})
        await asyncio.sleep(retry_s)


@router.get("/live", include_in_schema=False)
async def page() -> FileResponse:
    return FileResponse(UI / "live.html")


@router.get("/api/live")
async def stream(request: Request) -> StreamingResponse:
    """Server-sent events: the kept calls' events, then each new one."""
    calls: LiveCalls = request.app.state.live

    async def events() -> AsyncIterator[str]:
        backlog, page = calls.open()
        try:
            for event in backlog:
                yield _sse(event)
            while not await request.is_disconnected():
                try:
                    yield _sse(await asyncio.wait_for(page.get(), KEEP_ALIVE_S))
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            calls.close(page)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def _sse(event: Event) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
