"""The patient's open bookings before a new one (the user, 2026-12-02): all read out, and the caller
changes one of them (the tests said go into it) or goes on with the new booking."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from copy import deepcopy
from typing import Any, ClassVar

from cll_bot.adapters.livekit_agents.cll.jobs import existing, shared
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import FROM_NEW, OPEN_ASKED
from cll_bot.adapters.livekit_agents.cll.prompts import bookings as bookings_wording
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import ResolveStatus, StoredRequest

UPDATE = "update_booking"  # the job that changes an open booking (update_booking.py)
NEW = "home_sampling"  # the new booking's job


class OpenBookingSteps(Job):
    asks_open: ClassVar[bool] = True  # whether the patient's open bookings are offered before a new one

    async def _open_bookings(self) -> Step | None:
        """The registered patient's open bookings on the number whose visit is 2 hours or more away, all
        read out: the caller changes one of them (adds the tests said to it) or makes a new booking. None
        when there are none: a new patient, or a patient not asked, has none."""
        form = self.form
        if not self.asks_open or form.get("patient_details") != shared.REGISTERED:
            return None
        patient = form["patient"]
        _, theirs = await existing.on_number(self)  # the patient's own, that can still be changed
        if not theirs:
            form[OPEN_ASKED] = True
            return None
        told, urdu = existing.listed(theirs)
        tests = self._tests_named()
        # 2026-12-11: the tests said were already in the one open booking, and the caller was asked whether
        # to add them to it; they had to point out it would be added twice
        has_them = [booking for booking in theirs if not (await self._not_in(booking, tests))[1]]
        if tests and len(has_them) == len(theirs):
            where = "it" if len(theirs) == 1 else "them"
            ask = (
                f"tell the caller that {', '.join(tests)} is already in {where}, and ask whether they want a "
                "new booking for it all the same"
            )
            urdu_ask = bookings_wording.already_booked(urdu, patient, tests)
        elif tests:
            ask = f"ask whether to add {', '.join(tests)} to one of them or make a new booking for them"
            urdu_ask = bookings_wording.open_bookings(urdu, patient, tests)
        else:
            ask = "ask whether they want to change one of them or make a new booking"
            urdu_ask = bookings_wording.open_bookings(urdu, patient, tests)
        return Step(
            f"{patient} already has open home sampling bookings on this number: {told}. Read them all out "
            f"and {ask}. {common.example(urdu_ask)}",
            (existing.choose_tool(self, theirs, self._take_open, new=True),),
        )

    async def _take_open(self, booking: StoredRequest | None) -> str:
        """A new booking goes on to its address; an open booking chosen becomes a change of it, with the
        number and patient kept and the tests said added to it (those it has already are told). The new
        booking is kept aside, and put back if the caller goes back to it (`back_to_new`)."""
        form, state = self.form, self.state
        if booking is None:
            form[OPEN_ASKED] = True
            return await self.agent.next_step()
        change = {
            "phone": form["phone"],
            "patient": form["patient"],  # whose booking it is, so it is not asked again
            "patient_details": form["patient_details"],
            "asked_reference": booking.reference,
            FROM_NEW: deepcopy(form),
        }
        already, adding = await self._not_in(booking, self._tests_named())
        if adding:
            change["tests_said"] = adding
        del state.forms[self.key]
        state.forms[UPDATE] = change  # a change left half done earlier in the call gives way to this one
        note = (
            f"{', '.join(already)} is already in booking {booking.reference}, so it is not added again; tell "
            "the caller. "
            if already
            else ""
        )
        return note + await self.agent.switch(UPDATE)

    async def back_to_new(self) -> str:
        """The caller goes back to the new booking from the open one they had chosen to change: see
        `put_back_new`. A note for the LLM, or "" when there is no such change."""
        return put_back_new(self.state)

    async def _not_in(self, booking: StoredRequest, names: list[str]) -> tuple[list[str], list[str]]:
        """The tests named that the booking has already (by their names in the test list), and the others."""
        has = {test.get("id") for test in booking.data.get("tests", [])}
        already, adding = [], []
        chosen = {test["name"]: test["id"] for test in self.form.get("tests", [])}
        for name in names:
            test_id = chosen.get(name)
            if test_id is None:
                found = await self.services.find_test(name)
                if found.status == ResolveStatus.RESOLVED and found.candidates:
                    name, test_id = found.candidates[0].name, found.candidates[0].id
            (already if test_id is not None and test_id in has else adding).append(name)
        return already, adding

    def _tests_named(self) -> list[str]:
        """The tests the caller asked for so far: chosen, or said with the start tool."""
        return [test["name"] for test in self.form.get("tests", [])] + self.form.get("tests_said", [])


def put_back_new(state: Any) -> str:
    """The new booking put back as it was, its open bookings answered, when the change of an open booking
    it was turned into is left before the caller's yes to it (they go back to the new booking, or drop
    the change): the change is dropped. A note for the LLM; "" when the active request is no such change.
    """
    change = state.forms.get(UPDATE)
    if state.active != UPDATE or not change or FROM_NEW not in change or change.get("confirmed"):
        return ""
    state.forms[NEW] = {**change[FROM_NEW], OPEN_ASKED: True}
    del state.forms[UPDATE]
    state.active = None
    reference = (change.get("booking") or {}).get("reference") or change.get("asked_reference", "")
    return (
        f"Booking {reference} is left as it was; nothing in it is changed. The new booking goes on, and its "
        "open bookings are not asked about again. "
    )
