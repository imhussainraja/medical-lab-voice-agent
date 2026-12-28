from __future__ import annotations

import time
from collections.abc import Callable

from livekit import rtc
from livekit.agents import APIConnectionError, APIConnectOptions, stt
from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import AudioBuffer

from cll_bot.adapters.livekit.audio import frame_to_pcm
from cll_bot.core.errors import EndpointError
from cll_bot.core.ports import SpeechToText

LANGUAGE = "ur"
# What was heard, how long the port took and how long the caller spoke, in milliseconds
Heard = Callable[[str, float, float], None]


class PortSTT(stt.STT):
    """LiveKit STT backed by any SpeechToText port. Non-streaming: the session's VAD cuts utterances.

    `on_heard` is told each transcript with its timing (the live call screen shows it per turn).
    """

    def __init__(self, port: SpeechToText, on_heard: Heard | None = None) -> None:
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self._port = port
        self._on_heard = on_heard

    async def _recognize_impl(
        self,
        buffer: AudioBuffer,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions,
    ) -> stt.SpeechEvent:
        frame = rtc.combine_audio_frames(buffer)
        audio = frame_to_pcm(frame, self._port.sample_rate)
        started = time.perf_counter()
        try:
            text = await self._port.transcribe(audio)
        except EndpointError as e:
            raise APIConnectionError(str(e)) from e
        if self._on_heard is not None:
            self._on_heard(text, (time.perf_counter() - started) * 1000, frame.duration * 1000)
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            alternatives=[stt.SpeechData(language=LANGUAGE, text=text)],
        )
