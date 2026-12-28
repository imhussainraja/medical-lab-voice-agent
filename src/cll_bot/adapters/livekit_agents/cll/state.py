"""What a CLL call keeps in session.userdata: its jobs' answers and the lab-system services."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from cll_bot.adapters.livekit_agents.cll.services import CllServices
from cll_bot.adapters.livekit_agents.form_agent import Form
from cll_bot.adapters.livekit_agents.state import CallState


@dataclass
class CllFormsState(CallState):
    services: CllServices = field(kw_only=True, repr=False)
    today: date = field(default_factory=date.today)
    forms: dict[str, Form] = field(default_factory=dict)  # job -> the answers so far
    active: str | None = None  # the job being worked on
    told: list[str] = field(default_factory=list)  # names, numbers and addresses given in this call
    # The last number, patient and address given in this call, each with the booking's number it was given
    # for: the call's next request takes them over (jobs/shared.py carried_over)
    given: dict[str, tuple[str | None, Any]] = field(default_factory=dict)
    # A change that found no booking to change: the new booking for its tests keeps the number and patient
    # just given, without asking whether to keep them (the design, 2026-12-03)
    from_change: bool = False
    # Replies that answered nothing asked (cll/off_script.py): the turn of the last one that said nothing
    # and how many came in a row; the request in which a detail was refused and how many times
    unclear: tuple[int, int] = (0, 0)
    refused: tuple[str | None, int] = (None, 0)
    clock: Callable[[], datetime] = field(default=datetime.now, repr=False)  # the lab's local time

    def __post_init__(self) -> None:
        self.services = self.services.for_call(self._lab_failed)

    def _lab_failed(self, **failure: Any) -> None:
        self.tell("lab_failed", **failure)  # `tell` is looked up now: the conversation sets it later

    def private(self) -> list[str]:
        return super().private() + self.told

    def summary(self) -> dict[str, Any]:
        return {"active": self.active, "forms": json.loads(json.dumps(self.forms, default=str))}
