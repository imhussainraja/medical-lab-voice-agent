"""Check the hosted TTS and STT with real requests. The TTS output is fed to the STT.

Usage: python scripts/ping_endpoints.py [tts|all]
"""

from __future__ import annotations

import asyncio
import sys
import time

from dotenv import load_dotenv
from livekit import rtc

from cll_bot.adapters.livekit.audio import frame_to_pcm
from cll_bot.config.container import Container
from cll_bot.core.errors import EndpointError
from cll_bot.core.ports import SpeechToText, TextToSpeech

SAMPLE_TEXT = "السلام علیکم، اینونیمس لیب میں خوش آمدید۔ CBC ٹیسٹ کی فیس 1200 روپے ہے۔"
BYTES_PER_SAMPLE = 2


async def ping_tts(tts: TextToSpeech) -> bytes:
    start = time.perf_counter()
    first: float | None = None
    audio = bytearray()
    async for chunk in tts.synthesize(SAMPLE_TEXT):
        first = first or time.perf_counter() - start
        audio += chunk
    seconds = len(audio) / BYTES_PER_SAMPLE / tts.sample_rate
    print(
        f"TTS ok: first audio {first:.2f}s, total {time.perf_counter() - start:.2f}s, {seconds:.2f}s of audio"
    )
    return bytes(audio)


async def ping_stt(stt: SpeechToText, audio: bytes, sample_rate: int) -> None:
    frame = rtc.AudioFrame(audio, sample_rate, 1, len(audio) // BYTES_PER_SAMPLE)
    start = time.perf_counter()
    text = await stt.transcribe(frame_to_pcm(frame, stt.sample_rate))
    print(f"STT ok: {time.perf_counter() - start:.2f}s -> {text!r}")


async def main(mode: str) -> int:
    load_dotenv()
    container = Container.from_env()
    try:
        tts: TextToSpeech = container.build("tts")
        try:
            audio = await ping_tts(tts)
        finally:
            await tts.close()
        if mode == "all":
            await ping_stt(container.build("stt"), audio, tts.sample_rate)
    except EndpointError as e:
        print(f"FAILED: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "all")))
