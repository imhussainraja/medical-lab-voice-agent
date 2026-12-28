"""Which branch (asked only when the specialty sits at several), then which doctor there: 3 read out with
their fees, the rest only when the caller asks. With none free, the caller is told and asked again."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum lists of the tools built below are local variables.

from typing import Annotated

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import doctor as wording
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import Candidate

SHOWN_DOCTORS = 3  # doctors read out at once; the rest only when the caller asks


class BranchAndDoctorSteps(Job):
    async def _branch_step(self, notes: list[str]) -> Step | None:
        """The branch question; None when the specialty sits at one branch (it is taken)."""
        form = self.form
        branches = await self.services.branches(form["specialty"])
        if not branches:
            notes.append(f"No {form.pop('specialty')} doctor is available now; tell the caller.")
            return await self.step(notes)
        if len(branches) > 1:
            return Step(
                f"{form['specialty']} doctors sit at these branches: {', '.join(branches)}. Ask which "
                f"branch suits the caller. {common.example(wording.ask_branch(branches))}",
                (self._branch_tool(branches),),
            )
        form["branch"] = branches[0]
        return None

    async def _doctor_step(self, notes: list[str]) -> Step | None:
        """The doctors at the branch read out; None when there is one (it is taken)."""
        form = self.form
        doctors = await self.services.doctors(form["specialty"], form["branch"])
        if not doctors:
            notes.append(
                f"No {form.pop('specialty')} doctor is free at {form.pop('branch')}; tell the caller."
            )
            return await self.step(notes)
        if len(doctors) > 1:
            fees = [(doctor.name, await self._fee(doctor.id)) for doctor in doctors]
            listed = [f"{name} (fee {fee} rupees)" if fee else name for name, fee in fees]
            shown, more = listed[:SHOWN_DOCTORS], listed[SHOWN_DOCTORS:]
            rest = (
                f" Say there are {len(more)} more; only if the caller asks, read: {'; '.join(more)}."
                if more
                else ""
            )
            return Step(
                f"{form['specialty']} doctors at {form['branch']}: read out {'; '.join(shown)}.{rest} "
                f"Ask which one they want. {common.example(wording.ask_doctor(fees[:SHOWN_DOCTORS]))}",
                (self._doctor_tool(doctors),),
            )
        form["doctor"] = {"id": doctors[0].id, "name": doctors[0].name}
        return None

    async def _fee(self, doctor_id: str) -> str:
        """The doctor's fee as stored ('2,500'); empty when the data has none."""
        return common.price((await self.services.doctor_facts(doctor_id)).get("fee"))

    def _branch_tool(self, branches: list[str]) -> FunctionTool:
        @function_tool()
        async def choose_branch(
            branch: Annotated[str, enum_of(branches, "The branch the caller chose")],
        ) -> str:
            """Call with the branch the caller chose."""
            if stale := self.agent.stale("choose_branch"):
                return stale
            self.agent.remember("branch", branch)
            return await self.agent.next_step()

        return choose_branch

    def _doctor_tool(self, doctors: list[Candidate]) -> FunctionTool:
        by_name = {doctor.name: doctor for doctor in doctors}

        @function_tool()
        async def choose_doctor(
            doctor: Annotated[str, enum_of(list(by_name), "The doctor the caller chose")],
        ) -> str:
            """Call with the doctor the caller chose from the ones read out."""
            if stale := self.agent.stale("choose_doctor"):
                return stale
            self.agent.remember("doctor", {"id": by_name[doctor].id, "name": doctor})
            return await self.agent.next_step()

        return choose_doctor
