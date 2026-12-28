"""A doctor appointment (the design: docs/flows/doctor_appointment.design.mmd, the user, 2026-12-01).

A doctor by name, or a specialty -> branch (asked only when the specialty sits at several) -> doctor
(read out with the fee) -> the doctor's details and the caller's yes -> phone -> patient -> kept in the
request store; the team calls back to fix the time.

One file per part of the design (the user, 2026-12-08, as home_sampling/); this one holds the order of
the steps:
- which_doctor.py: a specialty, or a doctor by name (on leave: another is asked)
- branch_and_doctor.py: which branch, then which doctor there, read out with their fees
- closing.py: the doctor's details and the go-ahead, then the request kept
The phone and patient steps are shared with the other jobs (../shared.py).
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from collections.abc import Mapping
from typing import Any, ClassVar

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll.jobs import shared
from cll_bot.adapters.livekit_agents.cll.jobs.doctor.branch_and_doctor import BranchAndDoctorSteps
from cll_bot.adapters.livekit_agents.cll.jobs.doctor.closing import ClosingSteps
from cll_bot.adapters.livekit_agents.cll.jobs.doctor.which_doctor import WhichDoctorSteps
from cll_bot.adapters.livekit_agents.cll.prompts import doctor as wording
from cll_bot.adapters.livekit_agents.form_agent import Step


class DoctorAppointment(WhichDoctorSteps, BranchAndDoctorSteps, ClosingSteps):
    key = "doctor_appointment"
    title = wording.TITLE
    urdu = wording.URDU
    offered = wording.OFFERED
    wanted = wording.WANTED
    service = wording.SERVICE
    start_tool = "start_doctor_appointment"
    answers = ("specialty", "branch", "doctor", "phone", "patient")
    depends: ClassVar[Mapping[str, tuple[str, ...]]] = {
        **shared.PATIENT_DEPENDS,
        "specialty": ("branch", "doctor", "go_ahead"),
        "branch": ("doctor", "go_ahead"),
        "doctor": ("go_ahead",),
    }
    booking = ("appointment", wording.FOR_APPOINTMENT)
    carries = ("phone", "patient", "patient_details")
    restarts = True  # another doctor or specialty mid-request goes through its start tool
    named_by = frozenset(
        {"doctor", "dr", "daktar", "doc", "appointment", "apointment", "specialist", "checkup"}
    )
    named_rank = 0

    def start(self) -> FunctionTool:
        @function_tool()
        async def start_doctor_appointment(doctor_or_specialty: str) -> str:
            """Call when the caller wants an appointment (consultation) with a doctor, also in the middle of
            another request, or wants to go on with one left half done. Never when they say they do not
            want one.

            Args:
                doctor_or_specialty (str): The doctor's name or the kind of doctor the caller already said,
                    e.g. "gynae" or "Dr Sara Nawaz"; "" if none
            """
            said = doctor_or_specialty.strip()
            first = (lambda: self._take_doctor(said)) if said else None
            return await self.agent.switch(self.key, first)

        return start_doctor_appointment

    async def step(self, notes: list[str]) -> Step:
        form = self.form
        if "specialty" not in form:
            return await self._specialty_step()
        if "branch" not in form and (step := await self._branch_step(notes)):
            return step
        if "doctor" not in form and (step := await self._doctor_step(notes)):
            return step
        facts = await self.services.doctor_facts(form["doctor"]["id"])
        if not form.get("go_ahead"):
            return self._go_ahead_step(facts)
        if "phone" not in form:
            return shared.phone_step(self)
        if not shared.patient_done(form):
            return await shared.patient_step(self)
        return await self._close(facts, notes)

    def shown(self, answer: str, value: Any) -> str:
        return value["name"] if answer == "doctor" else str(value)
