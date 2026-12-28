"""Runs an example's agents behind the Conversation port: one text-only AgentSession per call.

A turn hands the caller's text to the session (a LiveKit run) and then waits until the agent is idle:
listening, with nothing said or done for `settle_s`. The reply is every assistant message of the turn.
Waiting for idle, not only for the run, matters: when a TaskGroup ends inside a tool, LiveKit 1.8.10
ends the run before the tool carries on, and what the tool does next (a reply, the next task's
question) would be left out. A task can span several turns: it asks its question, the turn ends, and
the caller's next text goes to it.

What happens is read from the session's events and told to the listeners (the call log, the live call
screen): start, caller, tool_call, tool_output, handoff, bot, error and end, and what the call's
state tells (`CallState.tell`, e.g. lab_failed).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Self

from livekit.agents import (
    Agent,
    AgentSession,
    AgentStateChangedEvent,
    ConversationItemAddedEvent,
    FunctionToolsExecutedEvent,
)
from livekit.agents.voice.events import ToolCallStarted, ToolExecutionUpdatedEvent
from livekit.agents.voice.run_result import RunResult

from cll_bot.adapters.livekit_agents.config import AgentLlmConfig, TurnConfig
from cll_bot.adapters.livekit_agents.model import AgentLlm
from cll_bot.adapters.livekit_agents.state import CallState
from cll_bot.core.models import TurnResult
from cll_bot.core.text import spoken

logger = logging.getLogger(__name__)

Listener = Callable[[str, str, Mapping[str, Any]], None]
NewCall = Callable[[str | None], tuple[Agent, CallState]]  # caller's number -> first agent, call state

APOLOGY = "Sorry, I am having trouble right now. Please say that again in a moment."
IDLE = frozenset({"listening", "idle"})  # agent states with nothing in progress
POLL_S = 0.05


@dataclass
class _Call:
    session: AgentSession[CallState]
    state: CallState
    said: list[str] = field(default_factory=list)  # the assistant's messages in the current turn
    last_event: float = field(default_factory=time.monotonic)  # when the session last did something
    turn: asyncio.Lock = field(default_factory=asyncio.Lock)  # LiveKit runs one turn at a time


class AgentConversation:
    """Implements the Conversation port; `new_call` builds each call's first agent and its state."""

    def __init__(self, new_call: NewCall, model: AgentLlm, turns: TurnConfig) -> None:
        self._new_call = new_call
        self._model = model
        self._turns = turns
        self._calls: dict[str, _Call] = {}
        self.listeners: list[Listener] = []
        self.owned: list[Any] = []  # closed with the conversation: the call log and feed it tells

    @classmethod
    def from_env(cls, **ports: Any) -> Self:
        """`ports`: the other ports a conversation class `needs`, built by the container."""
        return cls.with_llm(AgentLlm(AgentLlmConfig.from_env()), TurnConfig.from_env(), **ports)

    @classmethod
    def with_llm(cls, model: AgentLlm, turns: TurnConfig, **ports: Any) -> Self:
        """An example's conversation on this LLM, with the example's own data (each example defines it)."""
        raise NotImplementedError(f"{cls.__name__} does not say how to build its calls")

    async def start_call(self, call_id: str, caller_number: str | None) -> TurnResult:
        agent, state = self._new_call(caller_number)
        state.call_id = call_id
        state.tell = partial(self._tell, call_id)
        session = AgentSession[CallState](
            llm=self._model.llm,
            userdata=state,
            max_tool_steps=self._turns.max_tool_steps,
            conn_options=self._model.conn_options,
        )
        call = self._calls[call_id] = _Call(session, state)
        self._watch(call_id, call)
        self._tell(call_id, "start", caller=caller_number, private=state.private())

        async def greet() -> RunResult:  # the first agent's on_enter speaks first
            return await session.start(agent, capture_run=True, record=False)

        return await self._turn(call_id, call, greet)

    async def handle_turn(self, call_id: str, text: str) -> TurnResult:
        call = self._calls[call_id]
        call.state.turns += 1
        call.state.heard.append(text)
        self._tell(call_id, "caller", text=text)

        async def answer() -> RunResult:
            return call.session.run(user_input=text)

        return await self._turn(call_id, call, answer)

    async def end_call(self, call_id: str) -> None:
        call = self._calls.pop(call_id, None)
        if call is None:
            return
        try:
            async with call.turn:  # after a turn still running, never during it
                try:
                    await self._ending(call_id, call.session.current_agent)
                except Exception as e:  # the call ends anyway; the type only, as for a failed turn
                    logger.warning(
                        "ending the call failed", extra={"call_id": call_id, "reason": type(e).__name__}
                    )
            await call.session.aclose()
        finally:
            self._tell(call_id, "end")

    async def _ending(self, call_id: str, agent: Agent) -> None:
        """What a conversation does when a call ends, before its session closes (the caller may have hung
        up mid-request); nothing here."""

    async def close(self) -> None:
        for call_id in list(self._calls):
            await self.end_call(call_id)
        await self._model.aclose()
        for owned in self.owned:
            await owned.close()

    async def _turn(self, call_id: str, call: _Call, begin: Callable[[], Awaitable[RunResult]]) -> TurnResult:
        started = time.perf_counter()
        async with call.turn:
            call.state.controls.clear()
            call.said.clear()
            failed = False
            try:
                await (await begin())
            except Exception as e:  # the LLM failed, or a tool's error ended the run: keep the call
                # The type only: messages of LLM errors can hold the prompt, with personal data.
                logger.warning("agent turn failed", extra={"call_id": call_id, "reason": type(e).__name__})
                self._tell(call_id, "error", reason=type(e).__name__)
                failed = True
            await self._settle(call_id, call)
            reply = spoken("\n".join(call.said))
            if failed and not reply:  # what was said before a failure is kept
                reply = APOLOGY
            controls = list(call.state.controls)
            self._tell(
                call_id,
                "bot",
                text=reply,
                agent=_agent_id(call.session),
                events=[control.kind for control in controls],
                turn_ms=round((time.perf_counter() - started) * 1000),
                state=call.state.summary(),
                private=call.state.private(),
            )
        return TurnResult(reply, events=controls)

    async def _settle(self, call_id: str, call: _Call) -> None:
        """Wait until the agent is idle (listening, nothing to say, no LLM request running) and has been
        for `settle_s`; at most `max_turn_s`."""
        requests = self._model.requests
        deadline = time.monotonic() + self._turns.max_turn_s
        while time.monotonic() < deadline:
            idle = (
                call.session.agent_state in IDLE
                and call.session.current_speech is None
                and requests.in_flight == 0
            )
            quiet_since = max(call.last_event, requests.changed)
            if idle and time.monotonic() - quiet_since >= self._turns.settle_s:
                return
            await asyncio.sleep(POLL_S)
        logger.warning("agent still busy at the end of the turn", extra={"call_id": call_id})

    def _watch(self, call_id: str, call: _Call) -> None:
        """Follow the session's events: what is said, each tool call and its output, each handoff."""

        def touched() -> None:
            call.last_event = time.monotonic()

        def item_added(event: ConversationItemAddedEvent) -> None:
            touched()
            item = event.item
            if item.type == "message" and item.role == "assistant":
                if text := (item.text_content or "").strip():
                    call.said.append(text)
            elif item.type == "agent_handoff":
                self._tell(call_id, "handoff", old=item.old_agent_id, new=item.new_agent_id)

        def tool_updated(event: ToolExecutionUpdatedEvent) -> None:
            touched()
            if isinstance(event.update, ToolCallStarted):
                called = event.update.function_call
                self._tell(call_id, "tool_call", name=called.name, arguments=_parsed(called.arguments))

        def tools_executed(event: FunctionToolsExecutedEvent) -> None:
            touched()
            for output in event.function_call_outputs:
                if output is not None:
                    self._tell(
                        call_id, "tool_output", name=output.name, output=output.output, error=output.is_error
                    )

        def state_changed(event: AgentStateChangedEvent) -> None:
            touched()

        call.session.on("conversation_item_added", item_added)
        call.session.on("tool_execution_updated", tool_updated)
        call.session.on("function_tools_executed", tools_executed)
        call.session.on("agent_state_changed", state_changed)

    def _tell(self, call_id: str, event: str, **details: Any) -> None:
        for listener in self.listeners:
            listener(call_id, event, details)


def _parsed(arguments: str) -> Any:
    try:
        return json.loads(arguments) if arguments else {}
    except json.JSONDecodeError:
        return arguments


def _agent_id(session: AgentSession[CallState]) -> str | None:
    try:
        return session.current_agent.id
    except RuntimeError:  # the session is not running
        return None
