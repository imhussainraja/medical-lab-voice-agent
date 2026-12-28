"""A new home sampling booking (the design: docs/flows/home_sampling.design.mmd, the user, 2026-12-01).

Phone (the caller's own number is offered) -> the patients and saved addresses on it -> patient (the
names registered on that number; a new one is registered there) -> the patient's open bookings on the
number, if any, all read out: one of them is changed (the tests said go into it) or a new booking made
(the user, 2026-12-02) -> address (that number's saved ones; a new one is followed by a landmark near the
house, and saved with it on the number, the user, 2026-12-03) ->
tests (each must be in the test list, collected at home and for the patient's gender) -> the standard fee
and a discount card, then the amount to pay -> day -> time (the lab system's free times at a saved
address; otherwise the team fixes it) -> read-back and the caller's yes -> payment method -> a remark for
the team -> kept in the request store, whose reference is told. Once a test is chosen, add_tests and
remove_test stay on offer. update_booking.py changes such a booking on these same steps.

One file per part of the design (the user, 2026-12-08: the one file had grown to 750 lines); this one
holds the order of the steps:
- open_bookings.py: the patient's open bookings before a new one
- address.py: a saved address, or a new one and its landmark
- tests.py: the tests, checked and added or taken off
- amount.py: the fee, the discount card and the amount to pay
- visit.py: the day and the time (the lab system's free times, or the team)
- closing.py: read-back, the caller's yes, payment, remark, and the booking kept
- answers.py: values and form keys more than one of them uses
The phone and patient steps are shared with the other jobs (../shared.py).
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from collections.abc import Mapping
from typing import Any, ClassVar

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll.jobs import shared
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.address import AddressSteps
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.amount import AmountSteps
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import (
    FROM_NEW,
    NEW_ADDRESS,
    OPEN_ASKED,
    TEAM,
    TESTS_OPEN,
)
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.closing import ClosingSteps
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.open_bookings import OpenBookingSteps
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.tests import LabTestSteps
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.visit import VisitSteps
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.form_agent import Form, Step

INTERNAL = (
    "booking",
    "changed",
    "asked_reference",
    "tests_said",
    OPEN_ASKED,
    TESTS_OPEN,
    FROM_NEW,
)  # what a job keeps while the call goes on, not saved


class HomeSampling(OpenBookingSteps, AddressSteps, LabTestSteps, AmountSteps, VisitSteps, ClosingSteps):
    key = "home_sampling"
    title = wording.TITLE
    urdu = wording.URDU
    offered = wording.OFFERED
    wanted = wording.WANTED
    service = wording.SERVICE
    start_tool = "start_home_sampling"
    answers = ("phone", "patient", "address", "tests", "card", "day", "time", "payment")
    depends: ClassVar[Mapping[str, tuple[str, ...]]] = {
        # the addresses are the number's; open bookings are the patient's on the number
        "phone": (*shared.PATIENT_DEPENDS["phone"], OPEN_ASKED, "address", "time"),
        "patient": (*shared.PATIENT_DEPENDS["patient"], OPEN_ASKED),
        "address": ("time",),  # free times are per address
        "day": ("time",),
    }
    booking = ("test", wording.FOR_TEST)
    carries = ("phone", "patient", "patient_details", "address")
    named_by = frozenset(
        {"ghar", "ghr", "home", "sample", "sampling", "test", "tests", "booking", "bukking", "nayi", "naya"}
    )
    named_rank = 2

    def start(self) -> FunctionTool:
        @function_tool()
        async def start_home_sampling(tests: list[str]) -> str:
            """Call when the caller wants a new booking for a lab test sample taken at their home (home
            sampling), at once, also when they have named no test yet (then tests is []), also in the
            middle of another request, or when they want to go on with one left half done. E.g. "ghar pe
            test karwana hai", "meri booking kar dein", "g han" when you offered one, or a test they want
            done ("mny cbc ka test krwana h", "lipid profile karwana hai": then tests is ["cbc"] or
            ["lipid profile"]): naming a test to have it done is a booking, not a question about it.
            Not for a booking they already have: to change it or add a test to it, call
            start_update_booking; to cancel it, start_cancel_booking. Never when they say they do not
            want it (e.g. "ghar pe test nahi karwana", "koi test nahi karwana").

            Args:
                tests (list[str]): Tests the caller already named, in their words, e.g. "mny total rbc ka"
                    is ["total rbc"], "cbc krwana h" is ["cbc"]; [] if none
            """
            back = await self.back_to_new()  # from an open booking chosen to change, before its yes
            first = (lambda: self._keep_tests(tests)) if tests else None
            return back + await self.agent.switch(self.key, first)

        return start_home_sampling

    async def step(self, notes: list[str]) -> Step:
        form = self.form
        if "phone" not in form:
            return shared.phone_step(self)
        if not shared.patient_done(form):
            await shared.names_on_number(self)  # the patients and saved addresses, once the number is known
            await self._addresses()
            return await shared.patient_step(self)
        if OPEN_ASKED not in form and (step := await self._open_bookings()):
            return step
        if "address" not in form:
            return await self._address_step()
        if form["address"].get(NEW_ADDRESS):
            return self._landmark_step()
        await self._drop_unsuited(notes)
        if (said := form.pop("tests_said", None)) and (step := await self._said_tests(said, notes)):
            return step
        if ask := self._open_test():  # a test named that still waits to be chosen
            return Step(ask, () if form.get("tests") else (self._tests_tool(),))
        if not form.get("tests"):
            return Step(
                f"Ask which test they want to get done at home. {common.example(wording.ASK_TEST)}",
                (self._tests_tool(),),
            )
        if "card" not in form:
            return self._card_step()
        if "day" not in form:
            return self._day_step()
        if "time" not in form and (step := await self._time_step(notes)):
            return step
        if not form.get("confirmed"):
            return Step(
                f"Read the booking back to the caller and ask them to confirm it: {self._summary()}. "
                f"{common.example(wording.read_back(*self._read_back()))}",
                (self._confirm_tool(),),
            )
        return await self._close(notes)

    def data(self) -> Form:
        """What is kept in the request store: the answers, without what the job keeps for itself."""
        return {answer: value for answer, value in self.form.items() if answer not in INTERNAL}

    def kept(self, answer: str) -> Any:
        """The booking's answer before this call changed it (update_booking.py); a new booking has none."""
        return None

    def lasting_tools(self) -> tuple[FunctionTool, ...]:
        """add_tests at every step (2026-12-11: its start tool is no longer offered once the booking is
        open, and a test named early had no other tool); remove_test once a test is chosen."""
        return (self._tests_tool(), self._remove_tool()) if self.form.get("tests") else (self._tests_tool(),)

    def _before_tests_step(self) -> bool:
        form = self.form
        reached = (
            "phone" in form
            and shared.patient_done(form)
            and "address" in form
            and not form["address"].get(NEW_ADDRESS)
        )
        return not reached

    def shown(self, answer: str, value: Any) -> str:
        if answer == "tests":
            return ", ".join(test["name"] for test in value)
        if answer == "address":
            return value["text"]
        if answer == "time":
            return "the team fixes it" if value == TEAM else value["text"]
        if answer == "card":
            return value["card"] or "none"
        return str(value)
