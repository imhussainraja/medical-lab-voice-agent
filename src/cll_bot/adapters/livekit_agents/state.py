"""What every example keeps in a call's session.userdata."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from cll_bot.core.models import ControlEvent


def _untold(event: str, **details: Any) -> None:
    """No one listens (a state used outside a conversation)."""


@dataclass
class CallState:
    """The caller's number, the control events the tools ask for in the current turn and those asked for
    in the whole call.

    Examples extend it with their own fields and say which of them are personal data.
    """

    caller_number: str | None = None
    controls: list[ControlEvent] = field(default_factory=list)
    asked: set[str] = field(default_factory=set)  # the control kinds asked for in this call, any turn
    call_id: str | None = None  # set by the conversation when the call starts
    turns: int = 0  # the caller's turns so far, counted by the conversation
    # What the caller said in each turn (heard[0] is turn 1): tools check their values against it
    heard: list[str] = field(default_factory=list, repr=False)
    # Tells the call's listeners an event, e.g. tell("lab_failed", what=...); set with call_id.
    tell: Callable[..., None] = field(default=_untold, repr=False, compare=False)

    def private(self) -> list[str]:
        """The personal data in play, for the call log to mask."""
        return [self.caller_number] if self.caller_number else []

    def summary(self) -> dict[str, Any]:
        """What the chat screen shows of the state after each turn."""
        return {}
