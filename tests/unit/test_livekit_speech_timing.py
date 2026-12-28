"""The voice plugins tell each turn's speech timings, which the live call screen shows (the user,
2026-12-04), and the worker hangs up after the bot's goodbye."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from livekit import rtc

from cll_bot.adapters.livekit.stt_plugin import PortSTT
from cll_bot.adapters.livekit.tts_plugin import PortTTS
from cll_bot.adapters.livekit.worker import CallerWait, hang_up_after

RATE = 16000


class SlowSTT:
    sample_rate = RATE

    async def transcribe(self, pcm: bytes) -> str:
        await asyncio.sleep(0.05)
        return "ghar pe test karwana hai"


class SlowTTS:
    sample_rate = RATE

    async def synthesize(self, text: str) -> AsyncIterator[bytes]:
        await asyncio.sleep(0.03)  # before the first audio
        yield b"\0\0" * 160
        await asyncio.sleep(0.05)
        yield b"\0\0" * 160


async def test_stt_tells_what_it_heard_how_long_it_took_and_how_long_the_caller_spoke():
    heard: list[tuple[str, float, float]] = []
    stt = PortSTT(SlowSTT(), on_heard=lambda text, ms, audio_ms: heard.append((text, ms, audio_ms)))
    one_second = rtc.AudioFrame.create(RATE, 1, RATE)

    event = await stt.recognize([one_second])

    assert event.alternatives[0].text == "ghar pe test karwana hai"
    [(text, ms, audio_ms)] = heard
    assert text == "ghar pe test karwana hai" and ms >= 50 and round(audio_ms) == 1000


async def test_tts_tells_the_time_to_its_first_audio_and_to_its_last():
    spoken: list[tuple[str, float, float]] = []
    tts = PortTTS(SlowTTS(), on_spoken=lambda text, first_ms, ms: spoken.append((text, first_ms, ms)))

    async with tts.synthesize("جی، فرمائیے") as stream:
        frames = [audio async for audio in stream]

    assert frames
    [(text, first_ms, ms)] = spoken
    assert text == "جی، فرمائیے" and 30 <= first_ms < ms and ms >= 80


def test_the_callers_wait_runs_from_their_last_word_to_the_bots_voice():
    now = [100.0]
    wait = CallerWait(silence_s=0.55, clock=lambda: now[0])

    assert wait.speaking() is None  # the greeting: nobody spoke before it
    wait.stopped()  # the VAD heard the caller stop, 0.55 s after their last word
    now[0] = 108.0
    assert round(wait.speaking()) == 8550
    assert wait.speaking() is None  # told once per turn


async def test_the_bot_hangs_up_only_once_its_goodbye_has_played_out():
    goodbye = asyncio.get_running_loop().create_future()
    done: list[str] = []

    async def hang_up() -> None:
        done.append("hung up")

    ending = asyncio.create_task(hang_up_after(goodbye, hang_up, grace_s=0))
    await asyncio.sleep(0.02)
    assert done == []  # still speaking

    goodbye.set_result(None)
    await ending
    assert done == ["hung up"]
