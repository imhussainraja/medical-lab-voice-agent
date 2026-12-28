"""CallFeed inside one process, for tests and for runs without a database."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping
from typing import Any, Self

from cll_bot.adapters._common.feed import feed_event


class MemoryCallFeed:
    """Implements the CallFeed port: each subscriber gets the events recorded while it listens."""

    def __init__(self) -> None:
        self._subscribers: list[asyncio.Queue[dict[str, Any]]] = []

    @classmethod
    def from_env(cls) -> Self:
        return cls()

    def record(self, call_id: str, event: str, details: Mapping[str, Any]) -> None:
        line = feed_event(call_id, event, details)
        for queue in self._subscribers:
            queue.put_nowait(line)

    async def subscribe(self) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers.append(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers.remove(queue)

    async def close(self) -> None:
        pass
