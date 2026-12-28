"""The end of the appointment request: the doctor's days, timing and fee told and the caller's go-ahead;
after the number and the patient, the request is kept in the request store and the team calls back to fix
the time."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from typing import Any

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll.jobs.base import Job
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import doctor as wording
from cll_bot.adapters.livekit_agents.form_agent import Step


class ClosingSteps(Job):
    def _go_ahead_step(self, facts: dict[str, Any]) -> Step:
        name = self.form["doctor"]["name"]
        return Step(
            f"Tell the caller about {name} at {self.form['branch']}: {wording.doctor_details(facts)}. Say "
            "the timing with صبح, دوپہر, شام or رات. Ask whether to go ahead with the appointment. The "
            "time is never fixed in this call: if the caller asks for a day or time, tell them the lab's "
            f"team will call to fix it, and ask again, e.g. '{wording.TIME_BY_TEAM}'. "
            f"{common.example(wording.ask_go_ahead(name, common.price(facts.get('fee'))))}",
            (self._go_ahead_tool(),),
        )

    def _go_ahead_tool(self) -> FunctionTool:
        @function_tool()
        async def confirm_doctor(caller_said: str) -> str:
            """Call when the caller agrees, in any words, to go ahead with this doctor's appointment. A
            sound alone (e.g. "hmm") is no yes: call off_script.

            Args:
                caller_said (str): The caller's words of agreement, as they said them
            """
            if stale := self.agent.stale("confirm_doctor"):
                return stale
            if not caller_said.strip():
                return "Ask whether to go ahead with this doctor's appointment."
            if refused := self.agent.unless_agreed():
                return refused
            self.form["go_ahead"] = caller_said.strip()
            return await self.agent.next_step()

        return confirm_doctor

    async def _close(self, facts: dict[str, Any], notes: list[str]) -> Step:
        """The request is kept and the caller told the team will call; a failed save is kept for the team."""
        form = self.form
        reference = await self.services.save(self.key, self.state.call_id, form)
        address = facts.get("address", form["branch"])
        if reference is None:
            notes.append(
                "The appointment request could not be saved now; it is kept for the lab's team, who will "
                f"call the caller on {form['phone']}. Tell the caller. {common.example(wording.NOT_SAVED)}"
            )
            return self.agent.finish(self.key, notes)
        notes.append(
            f"The appointment request for {form['doctor']['name']} is passed on, reference number "
            f"{reference}. Tell the caller that the lab's team will call them on {form['phone']} to fix the "
            f"time, and that the branch address is {address}. "
            f"{common.example(wording.passed_on(reference, form['phone'], address))}"
        )
        return self.agent.finish(self.key, notes)
