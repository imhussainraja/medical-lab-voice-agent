from __future__ import annotations

import base64
import json

import pytest
from websockets.asyncio.server import ServerConnection

from cll_bot.adapters.stt_qwen_asr.client import (
    AUDIO_APPEND,
    AUDIO_COMMIT,
    SESSION_CREATED,
    TRANSCRIPT_COMPLETED,
    QwenAsrConfig,
    QwenAsrSTT,
)
from cll_bot.core.errors import EndpointError

AUDIO = bytes(range(256)) * 40  # longer than one 100 ms chunk at 16 kHz


async def test_streams_audio_in_chunks_and_returns_transcript(ws_server):
    received = bytearray()

    async def handler(ws: ServerConnection) -> None:
        await ws.send(json.dumps({"type": SESSION_CREATED, "session": {"id": "s1"}}))
        while (event := json.loads(await ws.recv()))["type"] == AUDIO_APPEND:
            received.extend(base64.b64decode(event["audio"]))
        assert event["type"] == AUDIO_COMMIT
        await ws.send(json.dumps({"type": TRANSCRIPT_COMPLETED, "transcript": " CBC ki fee "}))

    stt = QwenAsrSTT(QwenAsrConfig(url=await ws_server(handler)))

    assert await stt.transcribe(AUDIO) == "CBC ki fee"
    assert bytes(received) == AUDIO


async def test_requires_session_created_first(ws_server):
    async def handler(ws: ServerConnection) -> None:
        await ws.send(json.dumps({"type": "something.else"}))

    stt = QwenAsrSTT(QwenAsrConfig(url=await ws_server(handler)))
    with pytest.raises(EndpointError, match=r"session\.created"):
        await stt.transcribe(AUDIO)


async def test_unreachable_server_raises_endpoint_error():
    stt = QwenAsrSTT(QwenAsrConfig(url="ws://127.0.0.1:9", timeout_s=2))
    with pytest.raises(EndpointError):
        await stt.transcribe(AUDIO)


@pytest.mark.parametrize(("token", "expected"), [("hf_test", "Bearer hf_test"), ("", None)])
async def test_sends_token_only_when_configured(ws_server, token: str, expected: str | None):
    seen: list[str | None] = []

    async def handler(ws: ServerConnection) -> None:
        seen.append(ws.request.headers.get("Authorization"))
        await ws.send(json.dumps({"type": SESSION_CREATED}))
        while json.loads(await ws.recv())["type"] == AUDIO_APPEND:
            pass
        await ws.send(json.dumps({"type": TRANSCRIPT_COMPLETED, "transcript": "ok"}))

    stt = QwenAsrSTT(QwenAsrConfig(url=await ws_server(handler), token=token))

    assert await stt.transcribe(AUDIO) == "ok"
    assert seen == [expected]


def test_token_stays_out_of_repr():
    assert "hf_secret" not in repr(QwenAsrConfig(url="wss://x", token="hf_secret"))
