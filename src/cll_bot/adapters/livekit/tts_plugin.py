from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import aclosing

from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectionError, APIConnectOptions, tts, utils

from cll_bot.core.errors import EndpointError
from cll_bot.core.ports import TextToSpeech

NUM_CHANNELS = 1
# What was spoken, and in milliseconds the time to its first audio and to its last
Spoken = Callable[[str, float, float], None]


class PortTTS(tts.TTS):
    """LiveKit TTS backed by any TextToSpeech port.

    `on_spoken` is told each text spoken with its timing (the live call screen shows it per turn).
    """

    def __init__(self, port: TextToSpeech, on_spoken: Spoken | None = None) -> None:
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=port.sample_rate,
            num_channels=NUM_CHANNELS,
        )
        self.port = port
        self.on_spoken = on_spoken

    def synthesize(
        self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS
    ) -> _PortStream:
        return _PortStream(tts=self, input_text=text, conn_options=conn_options)


class _PortStream(tts.ChunkedStream):
    def __init__(self, *, tts: PortTTS, input_text: str, conn_options: APIConnectOptions) -> None:
        super().__init__(tts=tts, input_text=input_text, conn_options=conn_options)
        self._port = tts.port
        self._on_spoken = tts.on_spoken

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        output_emitter.initialize(
            request_id=utils.shortuuid(),
            sample_rate=self._port.sample_rate,
            num_channels=NUM_CHANNELS,
            mime_type="audio/pcm",
        )
        started = time.perf_counter()
        first_ms: float | None = None
        try:
            # Closed at once when the caller cuts in, so the port can stop the line.
            async with aclosing(self._port.synthesize(self.input_text)) as audio:
                async for chunk in audio:
                    if first_ms is None:
                        first_ms = (time.perf_counter() - started) * 1000
                    output_emitter.push(chunk)
        except EndpointError as e:
            raise APIConnectionError(str(e)) from e
        output_emitter.flush()
        if self._on_spoken is not None:
            total_ms = (time.perf_counter() - started) * 1000
            self._on_spoken(self.input_text, total_ms if first_ms is None else first_ms, total_ms)
