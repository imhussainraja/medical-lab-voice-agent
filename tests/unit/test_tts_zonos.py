"""The Hosted Urdu TTS (Zonos) adapter, against a fake server that speaks its WebSocket protocol."""

from __future__ import annotations

import json
from typing import Any

import pytest
from websockets.asyncio.server import ServerConnection

from cll_bot.adapters.tts_zonos.client import ZonosConfig, ZonosTTS
from cll_bot.core.errors import EndpointError

CHUNKS = [b"\x01\x00" * 10, b"\x02\x00" * 10]


def zonos_server(seen: dict[str, Any], *, sample_rate: int = 16000):
    """Speaks every line in order. Each connection's headers and requests are kept in `seen`."""

    async def handler(ws: ServerConnection) -> None:
        seen.setdefault("connections", []).append(dict(ws.request.headers))
        async for raw in ws:
            request = json.loads(raw)
            seen.setdefault("requests", []).append(request)
            if request["type"] != "speak":
                continue
            line = request["id"]
            await ws.send(json.dumps({"type": "start", "id": line, "sample_rate": sample_rate}))
            for chunk in CHUNKS:
                await ws.send(chunk)
            await ws.send(json.dumps({"type": "done", "id": line, "audio_seconds": 0.1}))

    return handler


def tts_for(url: str, **config: Any) -> ZonosTTS:
    return ZonosTTS(ZonosConfig(url=url, token="hf_test", api_key="key_test", **config))


async def collect(tts: ZonosTTS, text: str = "جی") -> bytes:
    return b"".join([chunk async for chunk in tts.synthesize(text)])


async def test_speaks_lines_on_one_connection_with_both_headers(ws_server):
    seen: dict[str, Any] = {}
    tts = tts_for(await ws_server(zonos_server(seen)))

    assert await collect(tts, "السلام علیکم۔") == b"".join(CHUNKS)
    assert await collect(tts, "جی، فرمائیے۔") == b"".join(CHUNKS)
    await tts.close()

    [headers] = seen["connections"]
    assert headers["authorization"] == "Bearer hf_test" and headers["x-api-key"] == "key_test"
    assert seen["requests"] == [
        {"type": "speak", "id": "line-1", "text": "السلام علیکم۔", "sample_rate": 16000},
        {"type": "speak", "id": "line-2", "text": "جی، فرمائیے۔", "sample_rate": 16000},
    ]


async def test_a_line_cut_short_is_cancelled_and_its_late_audio_skipped(ws_server):
    seen: dict[str, Any] = {}

    async def handler(ws: ServerConnection) -> None:
        async for raw in ws:
            request = json.loads(raw)
            seen.setdefault("requests", []).append(request)
            line = request["id"]
            if request["type"] == "cancel":
                await ws.send(b"\x09\x00" * 10)  # late audio of the cancelled line
                await ws.send(json.dumps({"type": "cancelled", "id": line}))
                continue
            await ws.send(json.dumps({"type": "start", "id": line, "sample_rate": 16000}))
            await ws.send(CHUNKS[0])
            if line == "line-2":
                await ws.send(CHUNKS[1])
                await ws.send(json.dumps({"type": "done", "id": line}))

    tts = tts_for(await ws_server(handler))
    first = tts.synthesize("پہلی بات۔")
    assert await anext(first) == CHUNKS[0]
    await first.aclose()  # the caller cut in

    assert await collect(tts, "دوسری بات۔") == b"".join(CHUNKS)
    await tts.close()
    assert [r["type"] for r in seen["requests"]] == ["speak", "cancel", "speak"]
    assert seen["requests"][1]["id"] == "line-1"


async def test_a_stale_connection_is_opened_again_once(ws_server):
    seen: dict[str, Any] = {}
    speak = zonos_server(seen)

    async def handler(ws: ServerConnection) -> None:
        if not seen.get("connections"):
            seen["connections"] = [{}]
            await ws.close()  # the kept connection dies between lines
            return
        await speak(ws)

    tts = tts_for(await ws_server(handler))
    await tts._connection()  # opened for the call; the server closes it

    assert await collect(tts) == b"".join(CHUNKS)
    await tts.close()
    assert len(seen["connections"]) == 2 and len(seen["requests"]) == 1


async def test_a_new_connection_that_fails_is_not_tried_again(ws_server):
    connections = []

    async def handler(ws: ServerConnection) -> None:
        connections.append(ws)
        await ws.close()

    tts = tts_for(await ws_server(handler))
    with pytest.raises(EndpointError, match="connection closed"):
        await collect(tts)
    assert len(connections) == 1


async def test_rejects_unexpected_sample_rate(ws_server):
    tts = tts_for(await ws_server(zonos_server({}, sample_rate=44100)))

    with pytest.raises(EndpointError, match="TTS_ZONOS_SAMPLE_RATE"):
        await collect(tts)


async def test_wrong_api_key_is_named(ws_server):
    async def handler(ws: ServerConnection) -> None:
        await ws.close(code=4401, reason="bad key")

    tts = tts_for(await ws_server(handler))
    with pytest.raises(EndpointError, match="wrong TTS_ZONOS_API_KEY"):
        await collect(tts)


async def test_server_error_event_raises(ws_server):
    async def handler(ws: ServerConnection) -> None:
        request = json.loads(await ws.recv())
        await ws.send(json.dumps({"type": "error", "id": request["id"], "message": "boom"}))
        await ws.wait_closed()

    tts = tts_for(await ws_server(handler))
    with pytest.raises(EndpointError, match="boom"):
        await collect(tts)
