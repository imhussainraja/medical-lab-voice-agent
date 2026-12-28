"""CLL's forms agent (ADAPTER_CONVERSATION=cll_forms): one agent, one form per job (cll/jobs/).

The forms design (form_agent.py) on the lab's own data: the caller can switch jobs and come back to a
half-filled one. The LLM gets the jobs' start tools and only the next step's tools; code works out the
step and checks every value against the lab's data. The agent knows only the list of jobs it is given:
the instructions, the start tools and change_detail come from what each job says about itself.
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum list of change_detail is a local variable.

from collections.abc import Awaitable, Callable, Sequence
from typing import Annotated, Any

from livekit.agents import Agent, FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.info import info_tool
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.jobs.shared import CARRIED, booking_number, carried_over
from cll_bot.adapters.livekit_agents.cll.off_script import off_script_tool
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import info as info_wording
from cll_bot.adapters.livekit_agents.cll.prompts import off_script as off_script_wording
from cll_bot.adapters.livekit_agents.cll.prompts import shared as shared_wording
from cll_bot.adapters.livekit_agents.cll.services import CllServices
from cll_bot.adapters.livekit_agents.cll.state import CllFormsState
from cll_bot.adapters.livekit_agents.form_agent import NO_STEP, FormAgent, Step
from cll_bot.adapters.livekit_agents.tools import end_call_tool, transfer_tool


def instructions(jobs: Sequence[type[Job]]) -> str:
    """The agent's instructions, in the order of LiveKit Academy's "Writing instructions" lesson: who it
    is, how to speak, the tools, the services, what never to do; the short-reply rule again at the end, as
    a model heeds the start and the end most.

    One text for the phone and the chat screen (no audio and text variants): the conversation's session
    is text-only on a phone call too, and the chat screen tests what a call gets.
    """
    first, *others = jobs
    asks = f"When the caller wants {first.wanted}, call {first.start_tool}" + "".join(
        f"; when they want {job.wanted}, call {job.start_tool}" for job in others
    )
    services = "\n".join(job.service for job in jobs)
    return (
        f"{common.lab([job.offered for job in jobs])}\n\n"
        f"{common.TOOL_FIRST}\n\n"
        "## Output rules\n"
        f"{common.MANNER}\n{common.URDU} {common.TIMES}\n{common.SHORT} {common.SPOKEN}\n\n"
        "## Tools\n"
        f"{common.NEGATIVE} {common.ASIDE}\n"
        f"{asks}, as soon as they ask, even in the middle of the other request (it is kept for later).\n"
        "A request goes step by step: each tool's result says what to say or ask next and which tool takes "
        "the caller's answer. Never answer a step's question for the caller, and never reply to their "
        "answer without its tool. Choose tests, doctors, branches, days and times only from what the tools "
        "offer. To change an earlier answer, call change_detail; if the caller no longer wants the request, "
        f"call stop_request. A question about a test (what it is for, preparation, fasting) goes to "
        f"{info_wording.TOOL} every time, also for a test already explained. If the caller wants a person "
        "or something you cannot do, offer transfer_to_human; when they are done, call end_call.\n\n"
        "## Services\n"
        f"{services}\n\n"
        "## Guardrails\n"
        f"{common.GUARDRAILS}\n\n"
        f"{common.TOOL_FIRST} {common.SHORT}"
    )  # 2026-12-02: the tool-first rule stands alone at the top and the end; the tools part says what a
    # step is before the test question, which had taken half of it


class CllFormsAgent(FormAgent):
    def __init__(self, jobs: Sequence[type[Job]]) -> None:
        self._jobs = {job.key: job(self) for job in jobs}
        starts = sorted((job.start() for job in self._jobs.values()), key=lambda tool: tool.id)
        super().__init__(
            instructions=instructions(jobs),
            tools=[
                transfer_tool(self._may_transfer, self._handover),
                end_call_tool(common.END_INSTRUCTIONS, before=self.keep_confirmed),
                info_tool(self),
                off_script_tool(self),
                self._so_far_tool(),
                self._stop_tool(),
                *starts,
            ],
            jobs={job.key: job.title for job in jobs},
            start_tools={job.key: job.start_tool for job in jobs},
            restarts={job.key for job in jobs if job.restarts},
        )
        self._cache: dict[str, Any] = {}  # the call's lab-system answers, asked once
        # A change is told back first (the user, 2026-12-03): the (job, answer) change_detail cleared,
        # until it is given again, and then what to tell, in English and Urdu
        self._changing: tuple[str | None, str] | None = None
        self._change_told: tuple[str, str] | None = None
        self._asks = "; ".join(f"{job.wanted} ({job.start_tool})" for job in jobs)
        # The words that ask for each request, the most telling first (heard.requests_named)
        self._named = {
            job.key: job.named_by for job in sorted(self._jobs.values(), key=lambda job: job.named_rank)
        }
        self._answer_tools = ""  # the tools that take the answer to the current step
        self._not_an_answer = -1  # the caller's turn whose words off_script took as no answer
        # The answers a request took over from earlier in the call, asked whether to keep or change them
        # before its own questions (the design; 2026-12-14: asked with the next question in one reply,
        # the model read out the open bookings and skipped it)
        self._keep_asked: tuple[str, list[str]] | None = None
        self.info_asked_which = -1  # the caller's turn in which test_info asked which test they meant

    def not_an_answer(self) -> None:
        """off_script took the caller's words in this turn as no answer: no step's tool takes them now
        (2026-12-10: after off_script 'refuses', the 9B model also pressed record_patient('marezz'))."""
        self._not_an_answer = self.state.turns

    def _may_transfer(self, state: Any) -> str | None:
        """None when the caller asked for a person (or agreed to one offered); else what to do instead."""
        lines = state.heard[-2:]
        if heard.asks_person(lines[-1:], offered=self._offered_person()) or heard.asks_person(lines, False):
            return None
        return (
            "The caller did not ask for a person, so the call is not transferred. Answer what they said "
            f"with the right tool. {self.answer_now() if state.active else NO_STEP}"
        )

    def _handover(self) -> dict[str, Any]:
        """For the person who takes a transferred call: each request not finished and its answers so far
        (the call-center test cases, 2026-12-14, S20)."""
        state = self.state
        return {
            "pending": [
                f"{self.jobs[job]}: {self._progress(job) or 'just started'}"
                for job, form in state.forms.items()
                if form or job == state.active
            ]
        }

    def _offered_person(self) -> bool:
        """Whether the bot's last reply before the caller's words offered them a person."""
        items = list(self.chat_ctx.items)
        users = [index for index, item in enumerate(items) if item.type == "message" and item.role == "user"]
        before = items[: users[-1]] if users else items
        said = next(
            (
                item.text_content or ""
                for item in reversed(before)
                if item.type == "message" and item.role == "assistant"
            ),
            "",
        )
        return any(word in said for word in heard.OFFERED_PERSON)

    def stale(self, tool_id: str) -> str | None:
        """Also refuses a step's tool when the caller has said nothing with a meaning since its question:
        "hmm" to the number question saved the caller's own number (2026-12-02)."""
        if refused := super().stale(tool_id):
            return refused
        if self._not_an_answer == self.state.turns:
            return off_script_wording.NOT_AN_ANSWER
        lines = self.heard_since_asked()
        if lines and not heard.meaningful(heard.words(lines)):
            return off_script_wording.NOISE_PRESSED
        return None

    def answer_now(self) -> str:
        """For a tool refused because the caller's words were not its answer: the current question's own
        tool now when their words answer it, else the question again (2026-12-11: after add_tests was
        refused on "23 saal", the 4B model asked a day of its own instead of registering the age)."""
        tools = self._answer_tools
        now = (
            f"If the caller's words answer the current question, call {tools} with them now. "
            if tools
            else ""
        )
        return f"{now}{self.again()}"

    def unless_agreed(self) -> str | None:
        """None when the caller's words since the question clearly say yes; else what to tell the LLM (the
        confirm tools: a read-back, a go-ahead, a cancellation)."""
        if heard.agrees(self.state.heard[-1:]):  # this turn's words: an earlier "nahi" is no veto
            return None
        return (
            "The caller has not clearly said yes, so nothing is confirmed; never say it is. If they want "
            "something changed, call change_detail; if they no longer want it (e.g. 'rehne do'), call "
            "stop_request; if they asked something, answer it. "
            f"{self.again()}"
        )

    def named_now(self) -> list[str]:
        """The requests the caller's words in this turn ask for; a request left half done first."""
        state = self.state
        kept = [key for key, form in state.forms.items() if form]
        return heard.requests_named(state.heard[-1:], self._named, prefer=kept)

    def _tool_nudge(self) -> str | None:
        if self.state.active is None:
            named = self.named_now()  # 2026-12-14: "ghar pe test bhi" after a saved booking: no tool
            if named:
                job = self._jobs[named[0]]
                return common.no_tool_named(job.wanted, job.start_tool)
            return common.no_tool_at_start(self._asks)
        tools = self._answer_tools or " or ".join(sorted(self._offered))
        answers = set(self._answer_tools.split(" or "))
        others = ", ".join(sorted(self._offered - answers - {"change_detail"}))
        return common.no_tool_at_step(tools, others) if tools else None

    def _reply_nudge(self, reply: str) -> str | None:
        """A reply mostly in English letters is asked for again in Urdu script (2026-12-14: the 4B model
        read a tool's English result out to the caller)."""
        return common.URDU_AGAIN if common.mostly_latin(reply) else None

    def _back_example(self, job: str) -> str:
        return f" ({common.example(shared_wording.go_on_with(self._jobs[job].urdu))})"

    async def on_enter(self) -> None:
        self.session.say(common.WELCOME)  # a fixed welcome: no LLM request, so no tool can be pressed

    # -- what the jobs use

    async def cached(self, key: str, load: Callable[[], Awaitable[Any]]) -> Any:
        if key not in self._cache:
            self._cache[key] = await load()
        return self._cache[key]

    def remember(self, answer: str, value: Any, private: str | None = None) -> None:
        self.form[answer] = value
        if private:
            self.state.told.append(private)
        if answer in CARRIED:  # offered again to the call's next request (the user, 2026-12-01)
            self.state.given[answer] = (booking_number(self._jobs[self.state.active]), value)
        # The patient is changed once known (patient_details), not when a name is first said
        changed = "patient" if answer == "patient_details" else None if answer == "patient" else answer
        if changed and self._changing == (self.state.active, changed):
            self._changing = None
            self.tell_change(*self._changed(changed))

    def tell_change(self, english: str, urdu: str) -> None:
        """Tell the caller a change first, in the next step's result: a test taken off or added, a new
        address, day, time, patient and so on (the user, 2026-12-03)."""
        self._change_told = (english, urdu)

    def _changed(self, answer: str) -> tuple[str, str]:
        """A changed answer, as told to the LLM and in Urdu."""
        form, job = self.form, self._jobs[self.state.active]
        if answer == "address":
            text = form["address"]["text"]
            return f"the new address {text} is noted", shared_wording.new_address(text)
        if answer == "day":
            day = form["day"]
            urdu = shared_wording.changed("دن", common.urdu_day(day))
            return f"the day is now {common.spoken_day(day)}", urdu
        if answer == "time" and isinstance(form["time"], dict):
            text = form["time"]["text"]
            at = common.clock(text)
            urdu = shared_wording.changed("وقت", common.urdu_time(at) if at else text)
            return f"the time is now {text}", urdu
        shown = job.shown(answer, form[answer])
        noun = shared_wording.CHANGED_NOUNS.get(answer, "تفصیل")
        return f"the {answer} is now {shown}", shared_wording.changed(noun, shown)

    def job_tools(self) -> tuple[FunctionTool, ...]:
        """The tools offered at every step of the active job: its own, and change_detail."""
        job = self._jobs[self.state.active]
        tools = list(job.lasting_tools())
        given = [answer for answer in job.answers if answer in self.form]
        if given:
            tools.append(self._change_tool(given))
        return tuple(tools)

    # -- moving between steps (form_agent.py)

    async def switch(self, job: str, first: Callable[[], Awaitable[str]] | None = None) -> str:
        """A new request takes over the number, patient and address already given in the call, and the
        caller is asked whether to keep them or change them (the design, 2026-12-01)."""
        state = self.state
        if state.active != job:
            form = state.forms.get(job) or {}
            if not form:
                # Two requests asked for at once: the other is offered once this one is done (the
                # switching rule)
                named = self.named_now()
                if len(named) > 1:
                    self.also_asked += [key for key in named if key != job and key not in self.also_asked]
            # Taken over: what the request has not got yet, on its own number (2026-12-14: a doctor
            # request resumed after a home sampling asked the patient's name again)
            carried = carried_over(self._jobs[job])
            same_number = form.get("phone") in (None, carried.get("phone"))
            taken = {answer: value for answer, value in carried.items() if answer not in form}
            taken = taken if same_number else {}
            # start_home_sampling with the tests after a change that found no booking: the number and
            # patient just given are kept, not asked about (the design's arrow)
            straight = not form and state.from_change and job == "home_sampling" and first is not None
            if not form:
                state.from_change = False
            state.forms[job] = {**form, **taken}
            if taken and not straight:
                self._keep_asked = (job, list(taken))
        return await super().switch(job, first)

    async def next_step(self) -> str:
        """The next step, after a change told back first, when there is one."""
        reply = await super().next_step()
        if self._change_told is None:
            return reply
        (english, urdu), self._change_told = self._change_told, None
        return f"First tell the caller the change: {english}. {common.example(urdu)} Then: {reply}"

    async def _step(self, notes: list[str]) -> Step:
        state = self.state
        if state.active is None:
            return Step(NO_STEP)
        if self._keep_asked and self._keep_asked[0] == state.active:
            step = self._keep_step(self._keep_asked[1])
        else:
            step = await self._jobs[state.active].step(notes)
        if state.active is None:  # the job is done
            self._answer_tools = ""
            return step
        answer = self._answer_tools = " or ".join(tool.id for tool in step.tools)
        # Mid-booking, the model answered a fasting question itself, wrongly, until each step named the
        # info tool (2026-11-26)
        hint = (
            f" When the caller answers, call {answer}; {info_wording.ASKED}; {off_script_wording.ASKED}."
            if answer
            else ""
        )
        lasting = self.job_tools()
        takes = answer or " or ".join(tool.id for tool in lasting)  # e.g. what to change: add_tests ...
        if takes and (said := self.may_answer()):  # what was said with a start or a change
            hint += f" {common.said_already(said, takes)}"
        return Step(step.say + hint, step.tools + lasting)

    def _keep_step(self, taken: list[str]) -> Step:
        """Whether to keep the answers taken over from earlier in the call, or change one (the design)."""
        form, job = self.form, self._jobs[self.state.active]
        shown = [f"{answer} {job.shown(answer, form[answer])}" for answer in job.answers if answer in taken]
        urdu = shared_wording.keep_or_change(
            form.get("phone", ""), form.get("patient"), (form.get("address") or {}).get("text")
        )
        return Step(
            f"Taken from earlier in this call: {', '.join(shown)}. Ask only whether to keep them or change "
            f"them; nothing else now. {common.example(urdu)} If they keep them, in any words (e.g. 'haan', "
            "'wohi theek hai'), call keep_details; to change one, call change_detail.",
            (self._keep_tool(),),
        )

    def _keep_tool(self) -> FunctionTool:
        @function_tool()
        async def keep_details(caller_said: str) -> str:
            """Call when the caller keeps the details taken from earlier in the call, in any words.

            Args:
                caller_said (str): The caller's words, as they said them
            """
            if stale := self.stale("keep_details"):
                return stale
            said = self.heard_since_asked()
            if heard.says_no(said) and not heard.says_any(heard.words(said), heard.YES):
                return (
                    "The caller did not keep them. Ask which detail to change; call change_detail. "
                    f"{self.again()}"
                )
            self._keep_asked = None
            return await self.next_step()

        return keep_details

    def _progress(self, job: str) -> str:
        form, shown = self.state.forms[job], self._jobs[job]
        return ", ".join(
            f"{answer}: {shown.shown(answer, form[answer])}" for answer in shown.answers if answer in form
        )

    def _change_tool(self, given: list[str]) -> FunctionTool:
        @function_tool()
        async def change_detail(
            detail: Annotated[str, enum_of(given, "The answer the caller wants to change")],
        ) -> str:
            """Call when the caller wants to change an answer they already gave; it is asked again."""
            if stale := self.stale("change_detail"):
                return stale
            if detail not in given:
                return f"Ask which answer to change: {', '.join(given)}."
            job = self._jobs[self.state.active]
            value = job.shown(detail, self.form[detail]) if detail in self.form else ""
            if not heard.names_detail(self.heard_since_asked(), detail, heard.words([value])):
                refused = f"The caller did not ask to change the {detail}, so nothing is changed."
                return f"{refused} {self.answer_now()}"
            for answer in [detail, *job.depends.get(detail, ()), "confirmed"]:
                self.form.pop(answer, None)
            self.words_may_answer()  # "din change karo, Monday": the new day may come with it
            if self._keep_asked and self._keep_asked[0] == self.state.active:
                self._keep_asked = None  # the keep-or-change question is answered
            self._changing = (self.state.active, detail)  # told back once given again
            job.on_change(detail)
            return await self.next_step()

        return change_detail

    def _stop_tool(self) -> FunctionTool:
        @function_tool()
        async def stop_request(reason: str) -> str:
            """Call when the caller no longer wants the request being made (a booking, a change or a
            cancellation), in any words, also in reply to a step's question, e.g. "rehne dein", "test
            nahi karwana", "mujhe nahi chahiye": it is dropped and nothing is saved.

            Args:
                reason (str): Why, in the caller's words
            """
            active = self.state.active
            other = next((key for key in self.named_now() if key != active), None)
            if active is not None and other is not None:
                # 2026-12-14: "nahi pehle doctor wala khatam karo" dropped the home sampling: the other
                # request first, this one kept ("pehle"), or this one dropped for the other
                if heard.says_any(heard.words(self.state.heard[-1:]), heard.FIRST):
                    return await self.switch(other)
                return await self.drop(then=other)
            return await self.drop()

        return stop_request

    def _so_far_tool(self) -> FunctionTool:
        @function_tool()
        async def request_so_far(question: str) -> str:
            """Call when the caller asks what is in their request so far (e.g. which or how many tests,
            the patient, the address, the day), what comes next, or how far a request left half done got
            (e.g. "pehle wala kahan tak hua tha?"). It changes nothing.

            Args:
                question (str): What they asked, in their words
            """
            state = self.state
            # Also the requests kept half done (2026-12-14: "pehle wala kahan tak hua tha?" pressed
            # change_detail)
            kept = [job for job, form in state.forms.items() if form and job != state.active]
            half = " (kept half done)"
            told = [
                f"The caller's request about {self.jobs[job]} so far{half if job in kept else ''}: "
                f"{self._progress(job) or 'nothing yet'}."
                for job in [*([state.active] if state.active else []), *kept]
            ]
            if not told:
                return f"No request is open. {NO_STEP}"
            then = (
                self.again()
                if state.active
                else (f"Then ask whether to go on with it; if they do, call its start tool. {NO_STEP}")
            )
            return (
                f"{' '.join(told)} Answer only what they asked, briefly, from this; never say it is booked "
                f"or saved. {then}"
            )

        return request_so_far

    # 2026-12-10: asked "ab mere kitny test add h" at the card step, the 4B model pressed apply_discount
    # ('none'), off_script or change_detail('tests'), which cleared the tests (3 of 3 wrong)

    async def keep_confirmed(self) -> str:
        """Before the call ends (end_call, or the caller hangs up): each request the caller said yes to
        but whose last questions were not asked is kept by its job; notes for the LLM."""
        notes = []
        for key, form in list(self.state.forms.items()):
            if form.get("confirmed"):
                self.state.active = key
                notes.append(await self._jobs[key].keep_confirmed())
        return " ".join(note for note in notes if note)

    async def drop(self, why: str = "", then: str | None = None) -> str:
        """Drop the active request, saving nothing (stop_request, a second refusal in off_script); `then`
        is the request the caller wants instead, started at once."""
        active = self.state.active
        if active is None:
            return f"No request is open. {NO_STEP}"
        if (instead := await self._jobs[active].dropped()) is not None:
            return instead
        notes = [
            why
            or f"The caller's request about {self.jobs[active]} is dropped; nothing is saved or cancelled. "
            f"Say kindly that it is no problem. {common.example(common.DROPPED)}"
        ]
        step = self.finish(active, notes)
        if then is not None:
            return " ".join([*notes, "Then:", await self.switch(then)])
        await self.offer(step.tools, step.say)
        return " ".join([*notes, step.say])

    def finish(self, job: str, notes: list[str]) -> Step:
        """A request's refusals (off_script) end with it."""
        if self.state.refused[0] == job:
            self.state.refused = (None, 0)
        return super().finish(job, notes)


def new_call(
    jobs: Sequence[type[Job]], services: CllServices, caller_number: str | None
) -> tuple[Agent, CllFormsState]:
    """A call's agent and state."""
    return CllFormsAgent(jobs), CllFormsState(caller_number=caller_number, services=services)
