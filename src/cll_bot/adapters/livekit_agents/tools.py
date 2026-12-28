"""Tools any agent can offer: handing the call to a person and ending it.

Neither acts on the call itself. Each asks for a control event, once a call, which the conversation
returns with the turn's reply; the voice worker (CallControl) or the chat screen carries it out. The
LLM reads each docstring as the tool's description. Each takes a reason: with no argument, the 4B model
on the Space wrote endless tabs after a tool's name until the request timed out (seen 2026-11-30).
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from collections.abc import Awaitable, Callable
from typing import Any, Literal

from livekit.agents import FunctionTool, RunContext
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.state import CallState
from cll_bot.core.models import ControlEvent

ControlKind = Literal["transfer", "hangup"]
CALL_ENDING = "The call is already ending: do not call any tool again; just say goodbye."
ALREADY_ASKED = "That was already done in this call: do not call it again."

END_CALL_DESCRIPTION = """Ends the current call.

Call when:
- The user clearly indicates they are done, in any words or spelling, also short Roman Urdu (e.g.,
  "that's all, bye").
- The user refuses to provide the information asked for or does not cooperate.

Do not call when:
- The user asks to pause, hold, or transfer.
- Intent is unclear.

This is the final action: no further interaction with the user is possible after it.

Args:
    reason (str): Why the call ends, in a few words, e.g. "the caller is done"
"""


TRANSFER_DESCRIPTION = """Called when the user asks to speak to a human agent. This will put the user on
hold while a human agent is connected.

Ensure that the user has confirmed that they wanted to be transferred. Do not start transfer
until the user has confirmed.
Examples on when the tool should be called:
----
- User: Can I speak to your supervisor?
- Assistant: Yes of course.
----
- Assistant: I'm unable to help with that, would you like to speak to a human agent?
- User: Yes please.
----

Args:
    reason (str): What the caller needs a person for, in a few words
"""


def transfer_tool(
    check: Callable[[CallState], str | None] | None = None,
    handover: Callable[[], dict[str, Any]] | None = None,
) -> FunctionTool:
    """The transfer_to_human tool; `check` may refuse it (what to tell the LLM instead), e.g. when the
    caller asked for no person. The transfer event carries the reason and what `handover` gives (e.g. the
    requests not finished, for the person who takes the call)."""

    async def transfer_to_human(context: RunContext[CallState], reason: str) -> str:
        if check is not None and (refused := check(context.userdata)):
            return refused
        payload = {"reason": reason, **(handover() if handover else {})}
        return ask_once(
            context.userdata,
            "transfer",
            "The transfer has started. Ask the user to hold while you connect them to a human agent.",
            payload,
        )

    return function_tool(transfer_to_human, name="transfer_to_human", description=TRANSFER_DESCRIPTION)


transfer_to_human = transfer_tool()


def end_call_tool(
    end_instructions: str = "Say goodbye to the user.", before: Callable[[], Awaitable[str]] | None = None
) -> FunctionTool:
    """The end_call tool; `end_instructions` tell the LLM what to say last. `before` runs first, once (an
    agent keeping what the caller already agreed to), and its note is told before the goodbye."""

    async def end_call(context: RunContext[CallState], reason: str) -> str:
        state = context.userdata
        first = await before() if before and "hangup" not in state.asked else ""
        return " ".join(filter(None, [first, ask_once(state, "hangup", end_instructions)]))

    return function_tool(end_call, name="end_call", description=END_CALL_DESCRIPTION)


def ask_once(state: CallState, kind: ControlKind, reply: str, payload: dict[str, Any] | None = None) -> str:
    """Asks for the control event once a call. The 4B model pressed transfer_to_human and end_call in
    turn, six times in one turn (2026-11-24): a second press, or any after the hangup, is refused."""
    if "hangup" in state.asked:
        return CALL_ENDING
    if kind in state.asked:
        return f"{ALREADY_ASKED} {reply}"
    state.asked.add(kind)
    state.controls.append(ControlEvent(kind, payload or {}))
    return reply
