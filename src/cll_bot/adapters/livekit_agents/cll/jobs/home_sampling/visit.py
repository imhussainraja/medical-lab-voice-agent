"""The day and time of the visit: any day from today on; a time from the lab system's free times at a
saved address, otherwise the team fixes it. The time is checked once more before the booking is kept."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum lists of the tools built below are local variables.

from datetime import date
from datetime import time as clock_time
from typing import Annotated

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool
from pydantic import Field

from cll_bot.adapters.livekit_agents.cll import heard, when
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import TEAM
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import TimeSlot


class VisitSteps(Job):
    def _day_step(self) -> Step:
        """Any day from today on (the user, 2026-12-03: was the next 7 days); the next days are listed to
        help the tool with the caller's words."""
        listed = "; ".join(f"{iso} is {told}" for iso, told in wording.day_options(self.state.today).items())
        past = "; ".join(f"{iso} is {told}" for iso, told in wording.past_days(self.state.today).items())
        return Step(
            f"Ask which day the lab's staff should come. {common.example(wording.ASK_DAY)} Do not read out "
            f"the days. The next days, for the tool: {listed}. A later day can be booked too: pass its date. "
            f"The last days, already past (pass such a day as it is): {past}. If the caller names no day, "
            "call no tool and ask again.",
            (self._day_tool(),),
        )  # 2026-12-10: "guzra hwa saturday" was sent as the coming Saturday or Monday (3 of 3), and
        # "g btay ab agy kya krna h" as a day the model chose (2 of 3)

    def _day_tool(self) -> FunctionTool:
        @function_tool()
        async def choose_day(
            day: Annotated[str, Field(description="The day the caller chose, YYYY-MM-DD")],
        ) -> str:
            """Call with the day the caller chose for the sample collection: today or any later day.

            The caller says days in Roman Urdu. "Aaj" is today, "kal" is tomorrow, "parson" or "parso"
            is the day after tomorrow. Weekdays: peer is Monday, mangal Tuesday, budh Wednesday,
            jumeraat Thursday, juma Friday, hafta Saturday, itwaar Sunday. Find that word (today,
            tomorrow, day after tomorrow, or the weekday) in the last tool result's list of the next
            days and pass its date; for a day further ahead (a date, or a weekday of a later week),
            pass its date counting on from that list. A day already past ("guzra hua", "pichla", e.g.
            "guzra hua hafta" is last Saturday) is passed as that past date, never as a later one. If
            the caller's words do not agree (e.g. "parso, Wednesday" when the day after tomorrow is a
            Thursday), do not call this tool: ask which day they mean.
            """
            if stale := self.agent.stale("choose_day"):
                return stale
            # 2026-12-11: told "g btay ab agy kya krna h" at this question, the 4B model chose today
            lines = self.agent.heard_since_asked()
            if not heard.says_when(lines, "day"):
                return f"The caller has not said a day, so none is taken. {self.agent.answer_now()}"
            # The day the caller's words give wins over the model's (2026-12-14: "parson" was sent as the
            # day after it, "2 din pehle" as today)
            said = when.day_said(lines[-1:], self.state.today) or when.day_said(lines, self.state.today)
            try:
                chosen = said.day if said else date.fromisoformat(day.strip())
            except ValueError:
                return "Ask which day they mean."
            if chosen < self.state.today:
                return "That day has passed: ask which day from today on suits them."
            self.agent.remember("day", chosen.isoformat())
            return await self.agent.next_step()

        return choose_day

    async def _free_times(self) -> list[TimeSlot] | None:
        """The free times at the booking's address on its day; None when they cannot be asked (a new
        address with no map position, or the lab system fails)."""
        address = await self._address()
        return (
            await self.services.free_times(address, date.fromisoformat(self.form["day"])) if address else None
        )

    async def _time_step(self, notes: list[str]) -> Step | None:
        """The free times at a saved address; None when the team fixes the time."""
        free = await self._free_times()
        if not free:  # None: no map position or the lab system fails; []: no time left that day
            self.form["time"] = TEAM
            why = (
                "The free times cannot be looked up for this address"
                if free is None
                else "No free times are left on that day"
            )
            notes.append(f"{why}, so the team will call to fix the time.")
            return None
        day = date.fromisoformat(self.form["day"])
        return Step(wording.visit_times(day, [slot.time for slot in free]), (self._time_tool(free),))

    async def _taken_meanwhile(self, notes: list[str]) -> Step | None:
        """A time chosen in this call that was taken since: the lab system's free times are asked again
        before the booking is kept, and the 2 nearest are offered."""
        chosen = self.form["time"]
        if chosen == TEAM or (chosen, self.form["day"]) == (self.kept("time"), self.kept("day")):
            return None  # the team fixes it, or the booking's own time, unchanged
        free = await self._free_times()
        if free is None or any(slot.id == chosen["id"] for slot in free):
            return None
        del self.form["time"], self.form["confirmed"]
        if not free:  # none left that day: the team fixes the time, and the booking is read back again
            self.form["time"] = TEAM
            notes.append(f"{chosen['text']} was taken meanwhile and no other time is free that day.")
            return await self.step(notes)
        near = wording.nearest_times([slot.time for slot in free], chosen["text"])
        return Step(
            f"{chosen['text']} was taken meanwhile. Tell the caller the nearest free times, "
            f"{' and '.join(common.urdu_time(at) for at in near)}, and ask which one suits them.",
            (self._time_tool(free),),
        )

    def _time_tool(self, free: list[TimeSlot]) -> FunctionTool:
        by_time = {common.spoken_time(slot.time): slot.id for slot in free}

        @function_tool()
        async def choose_time(
            time: Annotated[
                str,
                enum_of(
                    list(by_time),
                    "The time the caller chose, with the hour they said unchanged, e.g. 'subah 10 baje' is "
                    "10:00 AM, 'dopahar 1 baje' is 1:00 PM",
                ),
            ],
        ) -> str:
            """Call with the time the caller chose for the sample collection, as a clock time with AM or PM.

            Keep the hour the caller said exactly as it is: if they say 10, the time starts with 10. Only
            add AM or PM from the part of the day they said: subah is AM; dopahar and shaam are PM; raat
            is PM in the evening and AM after midnight.

            The caller says times in Roman Urdu with the part of the day. Turn them into the clock time:
            "raat 12:30 baje" is 12:30 AM, "raat 2 baje" is 2:00 AM, "subah 7 baje" is 7:00 AM,
            "dopahar 12 baje" is 12:00 PM, "dopahar 1 baje" is 1:00 PM, "dopahar 3 baje" is 3:00 PM,
            "shaam 5 baje" is 5:00 PM, "raat 9 baje" is 9:00 PM. "Saarhe" adds half an hour
            ("saarhe 4" is 4:30), "sawa" a quarter ("sawa 4" is 4:15), "paune" takes a quarter off
            ("paune 4" is 3:45). Before calling, check that the hour and AM or PM are the ones the caller
            said. If the caller gives no part of the day and the hour could be morning or evening, ask.
            """
            if stale := self.agent.stale("choose_time"):
                return stale
            lines = self.agent.heard_since_asked()
            if not heard.says_when(lines, "time"):
                return f"The caller has not said a time, so none is taken. {self.agent.answer_now()}"
            time = _as_said(time, when.times_said(lines[-1:]) or when.times_said(lines), by_time)
            if time not in by_time:  # only first and last are said, so the caller may name one not free
                near = wording.nearest_times([slot.time for slot in free], time)
                if not near:
                    return "Ask the caller again which time suits them."
                return (
                    f"{time} is not free. Tell the caller the nearest free times, "
                    f"{' and '.join(common.urdu_time(at) for at in near)}, and ask which one suits them."
                )
            self.agent.remember("time", {"id": by_time[time], "text": time})
            return await self.agent.next_step()

        return choose_time


def _as_said(time: str, said: list[clock_time], by_time: dict[str, str]) -> str:
    """The time the caller's words give, over the model's (2026-12-14: "gyarah bje" was sent as 9:00 AM):
    the model's when the words allow it, else the free one they name, else the first they name (not free,
    so the nearest are offered)."""
    if not said:
        return time
    free = {common.clock(text): text for text in by_time}
    if common.clock(time) in said:
        return time
    return next((free[at] for at in said if at in free), common.spoken_time(said[0]))
