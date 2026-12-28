from __future__ import annotations

import json
from typing import Any

import pytest
from websockets.asyncio.server import ServerConnection

from cll_bot.adapters.tts_omnivoice.client import OmniVoiceConfig, OmniVoiceTTS
from cll_bot.core.errors import EndpointError

CHUNKS = [b"\x01\x00" * 10, b"\x02\x00" * 10]


def omnivoice_server(received: list[dict[str, Any]], *, sample_rate: int = 24000, complete: bool = True):
    async def handler(ws: ServerConnection) -> None:
        received.append(json.loads(await ws.recv()))
        await ws.send(json.dumps({"type": "started", "sample_rate": sample_rate}))
        for chunk in CHUNKS:
            await ws.send(chunk)
        if complete:
            await ws.send(json.dumps({"type": "complete", "duration_s": 0.1}))

    return handler


async def collect(tts: OmniVoiceTTS, text: str = "Ji") -> bytes:
    return b"".join([chunk async for chunk in tts.synthesize(text)])


async def test_streams_audio_and_sends_configured_request(ws_server):
    received: list[dict[str, Any]] = []
    url = await ws_server(omnivoice_server(received))
    tts = OmniVoiceTTS(OmniVoiceConfig(url=url, voice_id="male(naeem)", nfe_steps=8))

    assert await collect(tts, "Ji, address bataiye") == b"".join(CHUNKS)
    assert received == [
        {"text": "Ji, address bataiye", "language": "Urdu", "nfe_steps": 8, "voice_id": "male(naeem)"}
    ]


async def test_omits_voice_id_when_not_set(ws_server):
    received: list[dict[str, Any]] = []
    url = await ws_server(omnivoice_server(received))

    await collect(OmniVoiceTTS(OmniVoiceConfig(url=url)))
    assert "voice_id" not in received[0]


async def test_rejects_unexpected_sample_rate(ws_server):
    url = await ws_server(omnivoice_server([], sample_rate=16000))

    with pytest.raises(EndpointError, match="sample rate"):
        await collect(OmniVoiceTTS(OmniVoiceConfig(url=url)))


async def test_fails_when_closed_before_complete(ws_server):
    url = await ws_server(omnivoice_server([], complete=False))

    with pytest.raises(EndpointError, match="before 'complete'"):
        await collect(OmniVoiceTTS(OmniVoiceConfig(url=url)))


async def test_server_error_event_raises(ws_server):
    async def handler(ws: ServerConnection) -> None:
        await ws.recv()
        await ws.send(json.dumps({"type": "error", "message": "boom"}))

    url = await ws_server(handler)
    with pytest.raises(EndpointError, match="boom"):
        await collect(OmniVoiceTTS(OmniVoiceConfig(url=url)))
