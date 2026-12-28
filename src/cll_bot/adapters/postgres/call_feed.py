"""CallFeed over Postgres LISTEN / NOTIFY.

The voice worker and the chat server both reach the database already, so the live call screen
needs no other service. A notification is not stored: only a listening screen receives it.
Events are sent in order by one task per feed; a failed send is logged and never stops the call.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
from typing import Any, Self

from cll_bot.adapters._common.feed import feed_event
from cll_bot.adapters.postgres.database import DB_ERRORS, Database, DatabaseConfig, PostgresAdapter
from cll_bot.core.env import env_str
from cll_bot.core.errors import EndpointError

logger = logging.getLogger(__name__)

PAYLOAD_LIMIT = 7900  # bytes; Postgres refuses a NOTIFY payload of 8000 bytes or more
KEPT = ("call_id", "event", "at")  # never left out to fit the limit


@dataclass(frozen=True)
class CallFeedConfig:
    channel: str = "call_events"

    @classmethod
    def from_env(cls) -> CallFeedConfig:
        return cls(channel=env_str("CALL_FEED_CHANNEL", cls.channel))


class PostgresCallFeed(PostgresAdapter):
    """Implements the CallFeed port."""

    def __init__(self, database: Database, config: CallFeedConfig | None = None) -> None:
        super().__init__(database)
        self._config = config or CallFeedConfig()
        self._outbox: asyncio.Queue[str] = asyncio.Queue()
        self._sender: asyncio.Task[None] | None = None

    @classmethod
    def from_env(cls) -> Self:
        return cls(Database(DatabaseConfig.from_env()), CallFeedConfig.from_env())

    def record(self, call_id: str, event: str, details: Mapping[str, Any]) -> None:
        self._outbox.put_nowait(fitted(feed_event(call_id, event, details)))
        if self._sender is None or self._sender.done():
            self._sender = asyncio.get_running_loop().create_task(self._send())

    async def subscribe(self) -> AsyncIterator[dict[str, Any]]:
        heard: asyncio.Queue[str | None] = asyncio.Queue()  # None: the connection was lost

        def on_event(_connection: object, _pid: int, _channel: str, payload: str) -> None:
            heard.put_nowait(payload)

        def on_lost(_connection: object) -> None:
            heard.put_nowait(None)

        pool = await self._database.pool()
        try:
            async with pool.acquire() as connection:
                await connection.add_listener(self._config.channel, on_event)
                connection.add_termination_listener(on_lost)
                try:
                    while (payload := await heard.get()) is not None:
                        yield json.loads(payload)
                finally:
                    if not connection.is_closed():
                        await connection.remove_listener(self._config.channel, on_event)
                    connection.remove_termination_listener(on_lost)
        except DB_ERRORS as e:
            raise EndpointError(f"Postgres call feed: {type(e).__name__}") from e
        raise EndpointError("Postgres call feed: the connection was lost")

    async def close(self) -> None:
        if self._sender is not None:
            await self._sender  # what was recorded is sent before the pool closes
        await super().close()

    async def _send(self) -> None:
        while not self._outbox.empty():
            payload = self._outbox.get_nowait()
            try:
                pool = await self._database.pool()
                await pool.execute("SELECT pg_notify($1, $2)", self._config.channel, payload)
            except (EndpointError, *DB_ERRORS) as e:
                logger.warning("call feed event not sent", extra={"reason": type(e).__name__})


def fitted(line: dict[str, Any]) -> str:
    """The event as JSON within the NOTIFY limit: its largest details are left out, and named under
    "left_out", until it fits."""
    left_out: list[str] = []
    while True:
        payload = _json(line | ({"left_out": left_out} if left_out else {}))
        extra = [key for key in line if key not in KEPT]
        if len(payload.encode()) <= PAYLOAD_LIMIT or not extra:
            return payload
        largest = max(extra, key=lambda key: len(_json(line[key])))
        left_out.append(largest)
        line = {key: value for key, value in line.items() if key != largest}


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
