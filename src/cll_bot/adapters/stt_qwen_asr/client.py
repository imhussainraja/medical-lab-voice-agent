"""Qwen3-ASR realtime server, Anonymous Lab variant, over WebSocket.

Protocol (tested 2026-11-03, OpenAI Realtime event style): the server sends
{"type": "session.created", ...} on connect; we send base64 PCM16 mono chunks as
input_audio_buffer.append, then input_audio_buffer.commit, and read the text from
conversation.item.input_audio_transcription.completed. Re-check with
`python scripts/ping_endpoints.py` after server changes.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field

from cll_bot.adapters._common.websocket import connect
from cll_bot.core.env import env_float, env_int, env_str
from cll_bot.core.errors import EndpointError

SESSION_CREATED = "session.created"
AUDIO_APPEND = "input_audio_buffer.append"
AUDIO_COMMIT = "input_audio_buffer.commit"
TRANSCRIPT_COMPLETED = "conversation.item.input_audio_transcription.completed"
CHUNK_MS = 100
BYTES_PER_SAMPLE = 2


@dataclass(frozen=True)
class QwenAsrConfig:
    url: str
    token: str = field(default="", repr=False)  # HF access token when the server is a private Space
    sample_rate: int = 16000
    timeout_s: float = 10.0

    @classmethod
    def from_env(cls) -> QwenAsrConfig:
        return cls(
            url=env_str("STT_URL"),
            token=env_str("STT_TOKEN", cls.token),
            sample_rate=env_int("STT_SAMPLE_RATE", cls.sample_rate),
            timeout_s=env_float("STT_TIMEOUT_S", cls.timeout_s),
        )


class QwenAsrSTT:
    """Implements the SpeechToText port. One connection per utterance."""

    def __init__(self, config: QwenAsrConfig) -> None:
        self._config = config
        self.sample_rate = config.sample_rate
        self._chunk_bytes = config.sample_rate * CHUNK_MS // 1000 * BYTES_PER_SAMPLE

    @classmethod
    def from_env(cls) -> QwenAsrSTT:
        return cls(QwenAsrConfig.from_env())

    async def transcribe(self, audio: bytes) -> str:
        async with connect(
            self._config.url, message_timeout_s=self._config.timeout_s, bearer_token=self._config.token
        ) as ws:
            await ws.expect(SESSION_CREATED)
            for start in range(0, len(audio), self._chunk_bytes):
                chunk = audio[start : start + self._chunk_bytes]
                await ws.send_json({"type": AUDIO_APPEND, "audio": base64.b64encode(chunk).decode("ascii")})
            await ws.send_json({"type": AUDIO_COMMIT})
            async for message in ws.messages():
                if isinstance(message, dict) and message.get("type") == TRANSCRIPT_COMPLETED:
                    return str(message.get("transcript", "")).strip()
        raise EndpointError(f"{self._config.url}: connection closed before a transcript")
