"""Changing a home sampling booking (the user, 2026-12-01; adding a test is a change too).

Also reached from a new booking whose patient has an open booking the caller chose to change
(home_sampling/open_bookings.py, the user, 2026-12-02): the number and the booking are given, and tests
said for the new booking are added to it instead of asking what to change.

Phone -> the patient's name, matched on the number (no new patient) -> that patient's bookings on the
number that can still be changed (existing.py) -> what to change: tests added or
removed (add_tests, remove_test), or the patient, address, day or time asked again (change_detail) -> the
home sampling's own steps for what was cleared (a change to the tests asks the fee and the discount card
again) -> read-back and the caller's yes -> the payment method again when the tests changed -> the same
booking is updated in the request store, its reference kept.
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, ClassVar

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll.jobs import existing, shared
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling import HomeSampling
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import FROM_NEW, TEAM
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.open_bookings import NEW, put_back_new
from cll_bot.adapters.livekit_agents.cll.prompts import bookings as wording
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import StoredRequest

NO_CARD = {"card": None, "percent": 0}  # bookings made before discount cards were asked


class UpdateBooking(HomeSampling):
    key = "update_booking"
    title = wording.UPDATE_TITLE
    urdu = wording.UPDATE_URDU
    offered = wording.UPDATE_OFFERED
    wanted = wording.UPDATE_WANTED
    service = wording.UPDATE_SERVICE
    start_tool = "start_update_booking"
    # change_detail: the address, patient, day or time (the design); the number, as it is carried over;
    # the payment method (the call-center test cases, 2026-12-14: cash to card was refused). Tests are
    # added or taken off with add_tests and remove_test.
    answers = ("phone", "patient", "address", "day", "time", "payment")
    # Another number: its bookings are found again
    depends: ClassVar[Mapping[str, tuple[str, ...]]] = {
        **HomeSampling.depends,
        "phone": (*HomeSampling.depends["phone"], "booking"),
    }
    carries = ("phone",)
    last_test = wording.LAST_TEST  # open (the user, 2026-12-01): they will try it and decide
    asks_open = False  # the booking being changed is one of them
    finds_booking = True
    named_by = frozenset(
        {"change", "badal", "badalna", "badlo", "tabdeel", "tabdeeli", "update", "booking", "bukking"}
    )
    named_rank = 3

    def start(self) -> FunctionTool:
        @function_tool()
        async def start_update_booking(reference: str) -> str:
            """Call when the caller wants to change a home sampling booking they already have: add or
            remove a test, or change the patient, address, day or time; also in the middle of another
            request, or to go on with one left half done.

            Args:
                reference (str): The booking's reference number, only if the caller said it as the
                    booking's reference or booking number in this call; "" if they did not. Never make
                    one up, and never use a date, a day, a time, an amount or a phone number.
            """
            if self.state.active == NEW and self.agent.offers("choose_booking"):
                # The new booking's question whether to change an open booking: its own tool takes it
                # (2026-12-14: "HS-1001 wali change karni hai" there started a change that asked the
                # number and the patient again)
                return await self.agent.press("choose_booking", reference=reference.strip())
            return await self.agent.switch(self.key, existing.asked_reference(self, reference))

        return start_update_booking

    async def step(self, notes: list[str]) -> Step:
        form = self.form
        if "phone" not in form:
            return shared.phone_step(self)
        if "booking" not in form and not shared.patient_done(form):  # whose booking (the user, 2026-12-03)
            return await shared.patient_step(self)
        if "booking" not in form and (step := await existing.pick(self, notes, self._load, existing.UPDATE)):
            if self.state.active is None:  # none to change: tests to add go into a new booking with the
                self.state.from_change = True  # number and patient kept, from its address (the design)
            return step
        if not form.get("changed"):
            told = existing.details(self.data())[0]
            ask = common.example(wording.ASK_CHANGE)
            return Step(
                f"The booking, reference {form['booking']['reference']}: {told}. Tell the caller briefly "
                f"and ask what they want to change. {ask} When the caller answers, call add_tests or "
                "remove_test for the tests, or change_detail for the patient, address, day, time or "
                "payment method."
            )
        return await super().step(notes)

    def _load(self, booking: StoredRequest) -> None:
        """The booking's answers become the form's; the caller's yes is asked again after a change. Tests
        said for a new booking are added to it (the tests step takes them), so the change is known."""
        form = self.form
        phone, said, back = form["phone"], form.get("tests_said"), form.get(FROM_NEW)
        form.clear()
        answers = deepcopy(booking.data)  # changed in the form; the booking stays as it was, for `kept`
        form.update({answer: value for answer, value in answers.items() if answer != "confirmed"})
        form.update(phone=phone, booking={"reference": booking.reference, "data": booking.data})
        form.setdefault("card", NO_CARD)
        if said:
            form.update(tests_said=said, changed=True)
        if back is not None:  # the new booking it came from, put back if the caller goes back to it
            form[FROM_NEW] = back
        address = (form.get("address") or {}).get("text")
        self.state.told.extend(value for value in (form.get("patient"), address) if value)

    def kept(self, answer: str) -> Any:
        return self.form["booking"]["data"].get(answer)

    async def dropped(self) -> str | None:
        """A change made of a new booking's open booking, dropped: the new booking goes on (2026-12-11:
        told "nayi alag booking chahiye" there, the 4B model pressed stop_request and the new booking was
        lost with the change)."""
        note = put_back_new(self.state)
        return note + await self.agent.switch(NEW) if note else None

    def on_change(self, detail: str) -> None:
        if detail in ("phone", "booking"):  # another booking is chosen: it is loaded afresh
            return
        self.form["changed"] = True

    def tests_changed(self) -> None:
        """The fee, the discount card and the payment method are asked again (the user, 2026-12-01)."""
        super().tests_changed()
        self.form["changed"] = True
        self.form.pop("card", None)
        self.form.pop("payment", None)

    async def _close(self, notes: list[str]) -> Step:
        form = self.form
        before = [test["id"] for test in self.kept("tests") or []]
        tests_changed = before != [test["id"] for test in form["tests"]]
        if "payment" not in form and (tests_changed or self.kept("payment")):  # or the method changed
            return self._payment_step()
        if step := await self._taken_meanwhile(notes):
            return step
        reference = form["booking"]["reference"]
        team = form["time"] == TEAM
        if too_late := existing.too_late_now(self, existing.UPDATE):
            notes.append(too_late)
        elif await self.services.update(reference, self.data()):
            visit = "the team will call to fix the time" if team else "the lab's staff will come then"
            notes.append(
                f"Booking {reference} is changed; tell the caller, and that {visit}. "
                f"{common.example(wording.updated(reference, team))}"
            )
        else:
            notes.append(
                "The change could not be saved now; it is kept for the lab's team, who will call the caller "
                f"to complete it. Tell the caller. {common.example(wording.NOT_CHANGED)}"
            )
        return self.agent.finish(self.key, notes)

    def shown(self, answer: str, value: Any) -> str:
        return f"reference {value['reference']}" if answer == "booking" else super().shown(answer, value)
