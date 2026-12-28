"""The end of the booking: read-back and the caller's yes, the payment method, a remark for the team,
then the booking is kept in the request store (its time checked once more) and its reference told."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum lists of the tools built below are local variables.

from typing import Annotated, Any

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import NONE, TEAM
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.form_agent import Step

PAYMENTS = ["cash", "card"]


class ClosingSteps(Job):
    async def _close(self, notes: list[str]) -> Step:
        """After the caller's yes: the payment method, a remark, then the booking is kept (its time
        checked once more)."""
        form = self.form
        if "payment" not in form:
            return self._payment_step()
        if "remark" not in form:
            return Step(
                "Ask if they want to tell the lab's team anything else; give no example of what. "
                f"{common.example(wording.ASK_REMARK)} Whatever they answer, call record_remark, also when "
                "they have nothing to add ('none'), however they say it, e.g. 'nh shukriya', 'bas': the "
                "booking is saved only then, so never end the call here.",
                (self._remark_tool(),),
            )
        if step := await self._taken_meanwhile(notes):
            return step
        reference = await self.services.save(self.key, self.state.call_id, self.data())
        team = form["time"] == TEAM
        if reference is None:
            notes.append(
                "The booking could not be saved now; it is kept for the lab's team, who will call the caller "
                f"to complete it. Tell the caller. {common.example(wording.NOT_SAVED)}"
            )
        else:
            visit = "the team will call to fix the time" if team else "the lab's staff will come then"
            notes.append(
                f"The home sampling is booked, reference number {reference}; tell the caller, and that "
                f"{visit}. {common.example(wording.booked(reference, team))}"
            )
        return self.agent.finish(self.key, notes)

    async def keep_confirmed(self) -> str:
        """The call ends after the caller's yes to the read-back, before the payment and the remark: the
        booking is kept, as the caller was told it goes ahead (the user, 2026-12-10: told "nh shukriya" at
        the remark, the model pressed end_call and nothing was saved). The payment is left for the visit;
        a time taken meanwhile is left to the team."""
        form = self.form
        said = form["confirmed"]
        form.setdefault("payment", None)
        form.setdefault("remark", None)
        notes: list[str] = []
        if await self._taken_meanwhile(notes) is not None:  # it would ask the caller: no one to ask now
            form.update(time=TEAM, confirmed=said)
        await self._close(notes)
        return " ".join(notes)

    def _summary(self) -> str:
        """What the caller is asked to confirm: the patient's name (the user, 2026-12-03), the tests, the
        amount, the address, the day and the time."""
        form = self.form
        tests, _ = self._tests_total()
        amount = self._payable()
        cost = f", total {amount} rupees" if amount is not None else ""
        time = "the team will call to fix the time" if form["time"] == TEAM else f"at {form['time']['text']}"
        who = f"for {form['patient']}: " if form.get("patient") else ""
        return f"{who}{tests}{cost}; at {form['address']['text']}; {common.spoken_day(form['day'])}, {time}"

    def _read_back(self) -> tuple[str | None, str, int | None, str, str, Any]:
        """The read-back's values for the Urdu example: patient, tests, amount, address, day, clock time."""
        form = self.form
        at = None if form["time"] == TEAM else common.clock(form["time"]["text"])
        return (
            form.get("patient"),
            self._tests_total()[0],
            self._payable(),
            form["address"]["text"],
            form["day"],
            at,
        )

    def _confirm_tool(self) -> FunctionTool:
        @function_tool()
        async def confirm_booking(caller_said: str) -> str:
            """Call when the caller clearly says yes to the details read back to them, e.g. "haan theek
            hai", "ji sahi hai". If they want something changed, call change_detail instead; if they no
            longer want it, stop_request. A sound alone (e.g. "hmm") is no yes: call off_script. If they
            say something is wrong without saying what, call no tool: ask what should be changed.

            Args:
                caller_said (str): The caller's words of agreement, as they said them
            """
            if stale := self.agent.stale("confirm_booking"):
                return stale
            if not caller_said.strip():
                return "Ask the caller to confirm the details."
            if refused := self.agent.unless_agreed():
                return refused
            self.form["confirmed"] = caller_said.strip()
            return await self.agent.next_step()

        return confirm_booking

    def _payment_step(self) -> Step:
        return Step(
            "Ask how they will pay the lab's staff at the visit: cash or card. "
            f"{common.example(wording.ASK_PAYMENT)}",
            (self._payment_tool(),),
        )

    def _payment_tool(self) -> FunctionTool:
        @function_tool()
        async def choose_payment(
            method: Annotated[str, enum_of(PAYMENTS, "How the caller will pay")],
        ) -> str:
            """Call with how the caller will pay at the visit: "cash" (naqd) or "card", only when they
            say how they will pay. A question (e.g. "card pr discount ho ga?") is no answer: answer it
            if a tool's result told you, else say you do not have this information, and ask again."""
            if stale := self.agent.stale("choose_payment"):
                return stale
            if method not in PAYMENTS:
                return "Ask whether they will pay in cash or by card."
            lines = self.agent.heard_since_asked()
            if heard.pays_other_way(lines[-1:]):  # "easypaisa": no method the visit takes
                return (
                    "The caller named a way to pay that the lab's staff do not take: only cash or card. "
                    f"Tell them and ask again. {common.example(wording.ONLY_CASH_OR_CARD)}"
                )
            if not heard.pays_by(lines[-1:], method) and not heard.pays_by(lines, method):
                return (
                    f"The caller has not said they pay by {method}, so nothing is noted. If they asked "
                    "something, answer it if a tool's result told you, else say you do not have this "
                    f"information. {self.agent.again()}"
                )
            self.agent.remember("payment", method)
            return await self.agent.next_step()

        return choose_payment

    def _remark_tool(self) -> FunctionTool:
        @function_tool()
        async def record_remark(remark: str) -> str:
            """Call with what the caller wants the lab's team to know, as they said it (anything at
            all), or with "none" when they have nothing to add, in any words ("nahi", "nh shukriya",
            "bas"). The booking is saved only after it: never call end_call instead.

            Args:
                remark (str): The caller's note for the team, or "none"
            """
            if stale := self.agent.stale("record_remark"):
                return stale
            text = remark.strip()
            none = text.casefold() in NONE
            self.agent.remember("remark", None if none else text, private=None if none else text)
            return await self.agent.next_step()

        return record_remark
