"""LiveKit side of a call: joins the caller's room and connects audio to the Conversation port.

Each turn's speech timings go to the conversation's listeners, the live call screen and the call log
(the user, 2026-12-04): "vad" when the VAD has heard the caller stop (after its silence wait), "stt"
(what was heard and how long STT took), "tts" (how long to its first audio and to its last) and "wait"
(from the caller's last word to the bot's voice); the conversation itself tells them the LLM's reply
and its time ("bot", turn_ms).

A "hangup" control event ends the call the way LiveKit's own EndCallTool does: once the goodbye has
been spoken, the session is shut down and the room deleted, which drops the caller's SIP line. (That
tool cannot be used here: it closes the session of the LLM, which is the conversation's text-only one,
not this one in the room.)
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from livekit.agents import (
    Agent,
    AgentSession,
    AgentStateChangedEvent,
    JobContext,
    JobProcess,
    UserStateChangedEvent,
    llm,
)
from livekit.plugins import silero

from cll_bot.adapters.livekit.stt_plugin import PortSTT
from cll_bot.adapters.livekit.tts_plugin import PortTTS
from cll_bot.core.env import env_float
from cll_bot.core.models import TurnResult
from cll_bot.core.ports import Conversation, SpeechToText, TextToSpeech

logger = logging.getLogger(__name__)

CALLER_NUMBER_ATTRIBUTE = "sip.phoneNumber"
VAD_KEY = "vad"
SILENCE_KEY = "vad_silence_s"
# The silence the VAD waits for before the caller's speech counts as ended (Silero's default)
VAD_SILENCE_S = 0.55
# After the goodbye has played out: time for its last audio to reach the phone before the line drops
HANGUP_GRACE_S = 0.5

HangUp = Callable[[], Awaitable[None]]


def prewarm(proc: JobProcess) -> None:
    """Load Silero VAD once per worker process, not once per call."""
    silence = env_float("VAD_MIN_SILENCE_S", VAD_SILENCE_S)
    proc.userdata[VAD_KEY] = silero.VAD.load(min_silence_duration=silence)
    proc.userdata[SILENCE_KEY] = silence


class CallerWait:
    """How long the caller waits for the bot: from their last word (the VAD's end of speech, less the
    silence it waited for) to the bot's voice. A caller who speaks again starts it again."""

    def __init__(self, silence_s: float, clock: Any = time.perf_counter) -> None:
        self._silence_s = silence_s
        self._clock = clock
        self._last_word: float | None = None

    def stopped(self) -> None:
        self._last_word = self._clock() - self._silence_s

    def speaking(self) -> float | None:
        """The wait in milliseconds when the bot starts to speak after the caller; None otherwise."""
        if self._last_word is None:
            return None
        waited, self._last_word = (self._clock() - self._last_word) * 1000, None
        return waited


async def hang_up_after(speech: Awaitable[Any], hang_up: HangUp, grace_s: float = HANGUP_GRACE_S) -> None:
    """Hang up once `speech` (the goodbye) has played out, or was cut short by the caller."""
    await speech
    await asyncio.sleep(grace_s)
    await hang_up()


class CallAgent(Agent):
    """Sends each finished caller turn to the Conversation port and speaks its reply. No LLM."""

    def __init__(self, conversation: Conversation, call_id: str, hang_up: HangUp) -> None:
        super().__init__(instructions="")
        self._conversation = conversation
        self._call_id = call_id
        self._hang_up = hang_up
        self._ending: asyncio.Task[None] | None = None

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        text = (new_message.text_content or "").strip()
        if any(char.isalnum() for char in text):  # a transcript of only dots or commas said nothing
            self.speak(await self._conversation.handle_turn(self._call_id, text))

    def speak(self, result: TurnResult) -> None:
        speech = self.session.say(result.reply, allow_interruptions=result.interruptible)
        for event in result.events:
            if event.kind == "hangup" and self._ending is None:
                self._ending = asyncio.create_task(hang_up_after(speech, self._hang_up))
            elif event.kind != "hangup":
                logger.warning(
                    "control event %r is not handled yet", event.kind, extra={"call_id": self._call_id}
                )


async def handle_call(
    ctx: JobContext, conversation: Conversation, stt: SpeechToText, tts: TextToSpeech
) -> None:
    await ctx.connect()
    participant = await ctx.wait_for_participant()
    call_id = ctx.room.name
    caller_number = participant.attributes.get(CALLER_NUMBER_ATTRIBUTE)
    # Attribute names only: their values include the caller's number.
    logger.info("call started", extra={"call_id": call_id, "attributes": sorted(participant.attributes)})

    async def end_call() -> None:
        try:
            await conversation.end_call(call_id)
        finally:
            await conversation.close()
            await tts.close()

    ctx.add_shutdown_callback(end_call)

    def tell(event: str, **details: Any) -> None:
        """Tell the conversation's listeners (the live call screen, the call log) a voice event."""
        for listener in getattr(conversation, "listeners", ()):
            listener(call_id, event, details)

    def heard(text: str, ms: float, audio_ms: float) -> None:
        tell("stt", text=text, ms=round(ms), audio_ms=round(audio_ms))

    def spoken(text: str, first_audio_ms: float, ms: float) -> None:
        tell("tts", text=text, first_audio_ms=round(first_audio_ms), ms=round(ms))

    silence = ctx.proc.userdata[SILENCE_KEY]
    wait = CallerWait(silence)

    def user_state(event: UserStateChangedEvent) -> None:
        if event.old_state == "speaking" and event.new_state != "speaking":
            wait.stopped()
            tell("vad", silence_ms=round(silence * 1000))

    def agent_state(event: AgentStateChangedEvent) -> None:
        if event.new_state == "speaking" and (waited := wait.speaking()) is not None:
            tell("wait", ms=round(waited))

    async def hang_up() -> None:
        """The bot ended the call: close the session, then delete the room, which drops the caller."""
        logger.info("the bot ended the call", extra={"call_id": call_id})
        session.shutdown()
        await ctx.delete_room()
        ctx.shutdown(reason="the bot ended the call")

    agent = CallAgent(conversation, call_id, hang_up)
    session = AgentSession(
        vad=ctx.proc.userdata[VAD_KEY], stt=PortSTT(stt, on_heard=heard), tts=PortTTS(tts, on_spoken=spoken)
    )
    session.on("user_state_changed", user_state)
    session.on("agent_state_changed", agent_state)
    await session.start(room=ctx.room, agent=agent)
    agent.speak(await conversation.start_call(call_id, caller_number))
