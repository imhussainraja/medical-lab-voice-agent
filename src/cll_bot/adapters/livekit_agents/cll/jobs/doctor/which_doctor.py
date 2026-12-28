"""Which doctor, by name or by kind: a specialty chosen, or a doctor named (on leave: another is asked),
also when said with the start tool."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum lists of the tools built below are local variables.

from typing import Annotated

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import doctor as wording
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import ResolveResult, ResolveStatus


class WhichDoctorSteps(Job):
    async def _all_specialties(self) -> list[str]:
        return await self.agent.cached("all_specialties", lambda: self.services.specialties(all_of_them=True))

    async def _specialty_step(self) -> Step:
        specialties = await self._all_specialties()
        return Step(
            "Ask which doctor they want to see, by name, or what kind of doctor. "
            f"{common.example(wording.ASK_DOCTOR)} Do not read out the specialties. The specialties, "
            f"for the tool: {', '.join(specialties)}. The caller may name one in their own words (e.g. a "
            "skin doctor is a Dermatologist, a children's doctor a Child Specialist): pass the one they "
            "mean.",
            (self._specialty_tool(specialties), self._doctor_name_tool()),
        )

    async def _not_matched(self, said: str) -> str:
        """For a doctor or kind of doctor said that matched no name: the LLM picks the specialty meant."""
        specialties = await self._all_specialties()
        return (
            f"'{said}' matched no doctor's name and no specialty as said. If the caller means one of these "
            f"specialties, in their own words, call choose_specialty with it now: {', '.join(specialties)}. "
            "Otherwise ask which doctor or kind of doctor they want."
        )

    def _specialty_tool(self, specialties: list[str]) -> FunctionTool:
        @function_tool()
        async def choose_specialty(
            specialty: Annotated[str, enum_of(specialties, "The kind of doctor the caller wants")],
        ) -> str:
            """Call with the kind of doctor (specialty) the caller wants to see."""
            if stale := self.agent.stale("choose_specialty"):
                return stale
            if specialty not in await self.agent.cached("specialties", self.services.specialties):
                # every doctor of it is on leave (2026-12-14: "skin wala doctor" was asked again)
                return (
                    f"No {specialty} doctor is free now: they are on leave. Tell the caller and ask for "
                    f"another doctor or kind of doctor. {common.example(wording.none_free(specialty))}"
                )
            self.agent.remember("specialty", specialty)
            return await self.agent.next_step()

        return choose_specialty

    def _doctor_name_tool(self) -> FunctionTool:
        @function_tool()
        async def choose_doctor_by_name(name: str) -> str:
            """Call when the caller names the doctor they want to see, also when they ask about a doctor
            by name (e.g. their days, timing or fee): the doctor's details come with it.

            Args:
                name (str): The doctor's name, as the caller said it
            """
            if stale := self.agent.stale("choose_doctor_by_name"):
                return stale
            return await self._named_doctor(name)

        return choose_doctor_by_name

    async def _named_doctor(self, name: str, found: ResolveResult | None = None) -> str:
        found = found or await self.services.find_doctor(name)
        if not found.candidates:
            return await self._not_matched(name)
        if question := common.resolve_note(found, "doctor", name, "choose_doctor_by_name"):
            return question
        doctor = found.candidates[0]
        facts = await self.services.doctor_facts(doctor.id)
        if str(facts.get("status", "")).strip().casefold() == "on leave":
            self._clear("specialty")  # which doctor is asked again (the design)
            on_leave = (
                f"{doctor.name} is on leave; first tell the caller "
                f"({common.example(wording.on_leave(doctor.name))}), then ask for another doctor or "
                "specialty."
            )
            return f"{on_leave} {await self.agent.next_step()}"
        if self.form.get("doctor", {}).get("id") != doctor.id:
            self._clear("specialty")  # another doctor: the go-ahead is asked again (the design)
        self.form.update(
            specialty=facts["department"], branch=facts["area"], doctor={"id": doctor.id, "name": doctor.name}
        )
        return await self.agent.next_step()

    def _clear(self, answer: str) -> None:
        """Clear an answer and those that depend on it, as change_detail does."""
        for cleared in (answer, *self.depends.get(answer, ())):
            self.form.pop(cleared, None)

    async def _take_doctor(self, said: str) -> str:
        """A specialty or a doctor the caller named when asking for an appointment."""
        specialty = await self.services.find_specialty(said)
        if specialty.status == ResolveStatus.RESOLVED:
            if self.form.get("specialty") != specialty.candidates[0].name:
                self._clear("specialty")
            self.agent.remember("specialty", specialty.candidates[0].name)
            return await self.agent.next_step()
        doctor = await self.services.find_doctor(said)
        if doctor.status == ResolveStatus.RESOLVED:
            return await self._named_doctor(said, doctor)
        if specialty.status == ResolveStatus.CONFIRM:
            likely = specialty.candidates[0].name
            return f"The caller probably means {likely}; check with them. {await self.agent.next_step()}"
        await self.agent.next_step()  # the doctor's tools are offered
        if doctor.candidates:  # "Dr Ahmed": several doctors, asked which (2026-12-14: none was named)
            question = common.resolve_note(doctor, "doctor", said, "choose_doctor_by_name")
            return question or await self._named_doctor(said, doctor)
        return await self._not_matched(said)
