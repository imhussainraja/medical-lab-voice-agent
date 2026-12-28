"""OmniVoice TTS over WebSocket.

Protocol (tested 2026-11-02): one JSON request per connection, then
{"type": "started", "sample_rate": N}, binary PCM16 mono frames, {"type": "complete"}, close.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any

from cll_bot.adapters._common.websocket import connect
from cll_bot.core.env import env_float, env_int, env_str
from cll_bot.core.errors import EndpointError


@dataclass(frozen=True)
class OmniVoiceConfig:
    url: str
    language: str = "Urdu"
    voice_id: str = ""
    nfe_steps: int = 16
    sample_rate: int = 24000
    timeout_s: float = 30.0

    @classmethod
    def from_env(cls) -> OmniVoiceConfig:
        return cls(
            url=env_str("TTS_URL"),
            language=env_str("TTS_LANGUAGE", cls.language),
            voice_id=env_str("TTS_VOICE_ID", cls.voice_id),
            nfe_steps=env_int("TTS_NFE_STEPS", cls.nfe_steps),
            sample_rate=env_int("TTS_SAMPLE_RATE", cls.sample_rate),
            timeout_s=env_float("TTS_TIMEOUT_S", cls.timeout_s),
        )


class OmniVoiceTTS:
    """Implements the TextToSpeech port."""

    def __init__(self, config: OmniVoiceConfig) -> None:
        self._config = config
        self.sample_rate = config.sample_rate

    @classmethod
    def from_env(cls) -> OmniVoiceTTS:
        return cls(OmniVoiceConfig.from_env())

    async def synthesize(self, text: str) -> AsyncGenerator[bytes, None]:
        async with connect(self._config.url, message_timeout_s=self._config.timeout_s) as ws:
            await ws.send_json(self._request(text))
            async for message in ws.messages():
                if isinstance(message, bytes):
                    yield message
                elif message.get("type") == "started":
                    self._check_sample_rate(message)
                elif message.get("type") == "complete":
                    return
        raise EndpointError(f"{self._config.url}: connection closed before 'complete'")

    async def close(self) -> None:
        """Nothing to close: each line has its own connection."""

    def _request(self, text: str) -> dict[str, Any]:
        request: dict[str, Any] = {
            "text": text,
            "language": self._config.language,
            "nfe_steps": self._config.nfe_steps,
        }
        if self._config.voice_id:
            request["voice_id"] = self._config.voice_id
        return request

    def _check_sample_rate(self, started: dict[str, Any]) -> None:
        rate = started.get("sample_rate")
        if rate != self.sample_rate:
            raise EndpointError(f"TTS sample rate is {rate}, configured {self.sample_rate} (TTS_SAMPLE_RATE)")
