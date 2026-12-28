"""WebSocket client for endpoints that exchange JSON events and binary audio frames.

Convention shared by the STT and TTS servers: text frames are JSON objects with a "type"
field, binary frames carry audio, and {"type": "error"} reports a server-side failure.
Every failure surfaces as EndpointError so callers never handle library exceptions.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import websockets
from websockets.asyncio.client import ClientConnection

from cll_bot.core.errors import EndpointError

JsonEvent = dict[str, Any]
Message = JsonEvent | bytes


class JsonWebSocket:
    def __init__(self, connection: ClientConnection, url: str, message_timeout_s: float) -> None:
        self._connection = connection
        self._url = url
        self._message_timeout_s = message_timeout_s

    async def send_json(self, payload: JsonEvent) -> None:
        await self._connection.send(json.dumps(payload))

    async def receive(self) -> Message:
        try:
            raw = await asyncio.wait_for(self._connection.recv(), self._message_timeout_s)
        except TimeoutError:
            raise EndpointError(f"{self._url}: no message within {self._message_timeout_s}s") from None
        if isinstance(raw, bytes):
            return raw
        try:
            event = json.loads(raw)
        except json.JSONDecodeError:
            raise EndpointError(f"{self._url}: non-JSON text frame: {raw[:200]!r}") from None
        if event.get("type") == "error":
            raise EndpointError(f"{self._url}: server error: {event}")
        return event

    async def expect(self, event_type: str) -> JsonEvent:
        message = await self.receive()
        if isinstance(message, bytes) or message.get("type") != event_type:
            raise EndpointError(f"{self._url}: expected {event_type!r}, got {_describe(message)}")
        return message

    async def messages(self) -> AsyncIterator[Message]:
        """Yield messages until the server closes the connection normally."""
        while True:
            try:
                yield await self.receive()
            except websockets.ConnectionClosedOK:
                return


@asynccontextmanager
async def connect(
    url: str, *, message_timeout_s: float, bearer_token: str = "", headers: dict[str, str] | None = None
) -> AsyncIterator[JsonWebSocket]:
    """Open a connection. `message_timeout_s` bounds the handshake and each wait for a message.

    A non-empty `bearer_token` is sent as "Authorization: Bearer <token>" (e.g. a private HF Space);
    `headers` are sent too (e.g. an API key).
    """
    headers = dict(headers or {})
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    try:
        async with websockets.connect(
            url, open_timeout=message_timeout_s, max_size=None, additional_headers=headers or None
        ) as connection:
            yield JsonWebSocket(connection, url, message_timeout_s)
    except (OSError, TimeoutError, websockets.WebSocketException) as e:
        raise EndpointError(f"{url}: {type(e).__name__}: {e}") from e


def _describe(message: Message) -> str:
    return f"<{len(message)} bytes>" if isinstance(message, bytes) else repr(message)[:200]
