"""Cancelling a home sampling booking (the user, 2026-12-01).

Phone -> the patient's name, matched on the number (no new patient) -> that patient's bookings on the
number that can still be cancelled (existing.py) -> read-back with the patient's name, saying it cannot
be undone, and the caller's yes -> the booking is marked cancelled in the request store (kept).
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from collections.abc import Mapping
from typing import Any, ClassVar

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs import existing, shared
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling import HomeSampling
from cll_bot.adapters.livekit_agents.cll.prompts import bookings as wording
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.form_agent import NO_STEP, Step
from cll_bot.core.models import StoredRequest


class CancelBooking(Job):
    key = "cancel_booking"
    title = wording.CANCEL_TITLE
    urdu = wording.CANCEL_URDU
    offered = wording.CANCEL_OFFERED
    wanted = wording.CANCEL_WANTED
    service = wording.CANCEL_SERVICE
    start_tool = "start_cancel_booking"
    answers = ("phone", "patient", "booking")
    depends: ClassVar[Mapping[str, tuple[str, ...]]] = {
        "phone": (*shared.PATIENT_DEPENDS["phone"], "booking"),
        "patient": (*shared.PATIENT_DEPENDS["patient"], "booking"),
    }
    booking = HomeSampling.booking
    carries = ("phone",)
    finds_booking = True
    named_by = frozenset(heard.CANCEL)
    named_rank = 1

    def start(self) -> FunctionTool:
        @function_tool()
        async def start_cancel_booking(reference: str) -> str:
            """Call when the caller wants to cancel a home sampling booking they already have, also in the
            middle of another request.

            Args:
                reference (str): The booking's reference number, only if the caller said it as the
                    booking's reference or booking number in this call; "" if they did not. Never make
                    one up, and never use a date, a day, a time, an amount or a phone number.
            """
            if heard.removes_from_booking(self.state.heard[-1:]):  # a test taken off: a change
                return (
                    "The caller wants something taken out of a booking, not the booking cancelled: call "
                    "start_update_booking instead, now."
                )
            if not heard.asks_cancel(self.state.heard[-2:]):
                return (
                    "The caller did not ask to cancel a booking, so no cancellation is started. Answer what "
                    f"they said with the right tool. {self.agent.again() if self.state.active else NO_STEP}"
                )
            return await self.agent.switch(self.key, existing.asked_reference(self, reference))

        return start_cancel_booking

    async def step(self, notes: list[str]) -> Step:
        form = self.form
        if "phone" not in form:
            return shared.phone_step(self)
        if not shared.patient_done(form):  # whose booking (the user, 2026-12-03)
            return await shared.patient_step(self)
        if "booking" not in form and (step := await existing.pick(self, notes, self._load, existing.CANCEL)):
            return step
        reference = form["booking"]["reference"]
        told, urdu = existing.details(form["booking"]["data"], with_patient=True)
        if not form.get("confirmed"):
            return Step(
                f"Read the booking back, reference {reference}: {told}. Say that a cancelled booking cannot "
                "be brought back, and ask whether to cancel it. "
                f"{common.example(wording.cancel_read_back(reference, urdu))}",
                (self._confirm_tool(),),
            )
        if too_late := existing.too_late_now(self, existing.CANCEL):
            notes.append(too_late)
        elif await self.services.cancel(reference):
            done = wording.cancelled(reference)
            notes.append(f"Booking {reference} is cancelled; tell the caller. {common.example(done)}")
        else:
            notes.append(
                "The cancellation could not be saved now; the lab's team will call the caller to complete "
                f"it. Tell the caller. {common.example(wording.NOT_CHANGED)}"
            )
        return self.agent.finish(self.key, notes)

    def _load(self, booking: StoredRequest) -> None:
        self.form["booking"] = {"reference": booking.reference, "data": booking.data}
        address = (booking.data.get("address") or {}).get("text")
        self.state.told.extend(value for value in (booking.data.get("patient"), address) if value)

    def _confirm_tool(self) -> FunctionTool:
        @function_tool()
        async def confirm_cancel(caller_said: str) -> str:
            """Call when the caller clearly says yes to cancelling the booking read back to them, e.g.
            "haan cancel kar dein". If they do not want it cancelled, call stop_request. A sound alone
            (e.g. "hmm") is no yes: call off_script.

            Args:
                caller_said (str): The caller's words of agreement, as they said them
            """
            if stale := self.agent.stale("confirm_cancel"):
                return stale
            if not caller_said.strip():
                return "Ask the caller whether to cancel the booking."
            if refused := self.agent.unless_agreed():
                return refused
            self.form["confirmed"] = caller_said.strip()
            return await self.agent.next_step()

        return confirm_cancel

    def shown(self, answer: str, value: Any) -> str:
        return f"reference {value['reference']}" if answer == "booking" else str(value)
