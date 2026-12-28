"""Hosted Urdu TTS (Zonos) over WebSocket, from the API note of 2026-12-22 (tried live the same day).

One connection is kept open for the call (the adapter is built per call) and every line is spoken on it:
we send {"type": "speak", "id", "text", "sample_rate"}; the server answers
{"type": "start", "id", "sample_rate"},
binary PCM16 mono frames, then {"type": "done", "id"}. {"type": "cancel", "id"} stops a line (the caller
cut in) and is answered {"type": "cancelled", "id"}. Lines are spoken in the order sent. The audio frames
carry no id: they belong to the line of the last "start". Every request has two headers, the HF token
(private Space) and the API key; a wrong key closes the connection with code 4401.
The text is Urdu script; each sentence ends with a mark or a new line. Without "sample_rate" the server
speaks at 44100 Hz; with it, at the rate asked (16000 tried).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, suppress
from dataclasses import dataclass, field
from typing import Any

import websockets

from cll_bot.adapters._common.websocket import JsonWebSocket, connect
from cll_bot.core.env import env_float, env_int, env_str
from cll_bot.core.errors import EndpointError

WRONG_API_KEY = 4401
LINE_ENDS = ("done", "cancelled")


@dataclass(frozen=True)
class ZonosConfig:
    url: str = "wss://your-org-zonos3-tts.hf.space/v1/audio/stream"
    token: str = field(default="", repr=False)  # HF_TOKEN: the HF access token, also for the private Space
    api_key: str = field(default="", repr=False)
    sample_rate: int = 16000
    timeout_s: float = 30.0

    @classmethod
    def from_env(cls) -> ZonosConfig:
        return cls(
            url=env_str("TTS_ZONOS_URL", cls.url),
            token=env_str("HF_TOKEN"),
            api_key=env_str("TTS_ZONOS_API_KEY"),
            sample_rate=env_int("TTS_ZONOS_SAMPLE_RATE", cls.sample_rate),
            timeout_s=env_float("TTS_ZONOS_TIMEOUT_S", cls.timeout_s),
        )


class ZonosTTS:
    """Implements the TextToSpeech port. One line at a time on the call's connection."""

    def __init__(self, config: ZonosConfig) -> None:
        self._config = config
        self.sample_rate = config.sample_rate
        self._lock = asyncio.Lock()
        self._stack: AsyncExitStack | None = None
        self._ws: JsonWebSocket | None = None
        self._lines = 0
        self._speaking: str | None = None  # the line the audio frames now belong to

    @classmethod
    def from_env(cls) -> ZonosTTS:
        return cls(ZonosConfig.from_env())

    async def synthesize(self, text: str) -> AsyncGenerator[bytes, None]:
        async with self._lock:
            self._lines += 1
            line = f"line-{self._lines}"
            finished = yielded = False
            try:
                while True:
                    reused = self._ws is not None
                    try:
                        ws = await self._connection()
                        await self._send(ws, self._speak(line, text))
                        async for chunk in self._audio(ws, line):
                            yielded = True
                            yield chunk
                        finished = True
                        return
                    except EndpointError:
                        await self.close()
                        if yielded or not reused:
                            raise
                        # The kept connection had gone stale between lines: once more on a new one.
            finally:
                if not finished and self._ws is not None:
                    await self._cancel(line)

    def _speak(self, line: str, text: str) -> dict[str, Any]:
        return {"type": "speak", "id": line, "text": text, "sample_rate": self.sample_rate}

    async def close(self) -> None:
        stack, self._stack, self._ws, self._speaking = self._stack, None, None, None
        if stack is not None:
            with suppress(EndpointError):
                await stack.aclose()

    async def _connection(self) -> JsonWebSocket:
        if self._ws is None:
            stack = AsyncExitStack()
            self._ws = await stack.enter_async_context(
                connect(
                    self._config.url,
                    message_timeout_s=self._config.timeout_s,
                    bearer_token=self._config.token,
                    headers={"X-API-Key": self._config.api_key},
                )
            )
            self._stack = stack
        return self._ws

    async def _audio(self, ws: JsonWebSocket, line: str) -> AsyncGenerator[bytes, None]:
        """This line's audio. Frames and events left from a cancelled line before it are skipped."""
        while True:
            message = await self._receive(ws)
            if isinstance(message, bytes):
                if self._speaking == line:
                    yield message
                continue
            kind, of = message.get("type"), message.get("id")
            if kind == "start":
                self._speaking = of
                if of == line:
                    self._check_sample_rate(message)
            elif kind in LINE_ENDS and of == line:
                self._speaking = None
                return

    async def _cancel(self, line: str) -> None:
        """The caller cut in: stop the line, keeping the connection for the next one."""
        try:
            await self._send(self._ws, {"type": "cancel", "id": line})
        except (EndpointError, RuntimeError):
            await self.close()

    async def _send(self, ws: JsonWebSocket | None, payload: dict[str, Any]) -> None:
        if ws is None:
            raise EndpointError(f"{self._config.url}: not connected")
        try:
            await ws.send_json(payload)
        except websockets.ConnectionClosed as e:
            raise self._closed(e) from e

    async def _receive(self, ws: JsonWebSocket) -> dict[str, Any] | bytes:
        try:
            return await ws.receive()
        except websockets.ConnectionClosed as e:
            raise self._closed(e) from e

    def _closed(self, e: websockets.ConnectionClosed) -> EndpointError:
        code = e.rcvd.code if e.rcvd is not None else None
        hint = " (wrong TTS_ZONOS_API_KEY)" if code == WRONG_API_KEY else ""
        return EndpointError(f"{self._config.url}: connection closed, code {code}{hint}")

    def _check_sample_rate(self, start: dict[str, Any]) -> None:
        rate = start.get("sample_rate")
        if rate != self.sample_rate:
            raise EndpointError(
                f"TTS sample rate is {rate}, configured {self.sample_rate} (TTS_ZONOS_SAMPLE_RATE)"
            )
