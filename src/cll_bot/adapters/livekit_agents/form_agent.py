"""A form-filling agent (cll/agent.py builds CLL's jobs on it).

One agent stays on the call. Each job keeps its answers in a form in the call state (`forms`, and the
`active` job), so the caller can switch jobs at any moment and come back to a half-filled one. The LLM
always has the agent's own tools (those that start a job, transfer, end the call) and, besides them,
only the tools of the active form's next step: the subclass's `_step` works out that step, checks
every value and does the saving, and each tool's result tells the LLM what to say or ask next.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from livekit.agents import Agent, APIError, FunctionTool, llm
from livekit.agents.voice import ModelSettings

Form = dict[str, Any]
ANSWERED = ("message", "function_call", "function_call_output")  # chat items that show who spoke last
STALE = "That step is already done."
# With no step open, nothing else names end_call: told "nh shukriya" and "ok Allah hafiz" after a booking,
# the 4B model said goodbye itself and never pressed it (2026-12-02)
DONE = (
    "If the caller says in any words or spelling that they need nothing more (e.g. no, thanks, goodbye), "
    "call end_call at once, before you say anything."
)
ANYTHING_ELSE = f"Ask if they need anything else. {DONE}"
# Sent with the request again after the LLM server failed on the answer (2026-12-14: Ollama answered 500,
# "XML syntax error", when the 4B model wrote a malformed tool call, and the same request failed again)
FAILED = "Answer again: call at most one tool, with simple arguments, or reply in plain words."
MANY_WORDS = 6  # an opening line this long may give more than the request it starts
NO_STEP = f"Ask how else you can help. {DONE}"


@dataclass(frozen=True)
class Step:
    say: str  # what the LLM is to say or ask now
    tools: tuple[FunctionTool, ...] = ()  # the tools that take the caller's answer


class FormAgent(Agent):
    """The state must have `forms: dict[str, Form]` and `active: str | None`.

    `jobs`: job -> what it is, as told to the LLM; `start_tools`: job -> the tool that starts or
    resumes it. A job's start tool is not offered while the job is open, unless the job is in `restarts`:
    its start tool then takes a change of what the request is about (another doctor).
    """

    def __init__(
        self,
        *,
        jobs: Mapping[str, str],
        start_tools: Mapping[str, str],
        restarts: Collection[str] = (),
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.jobs = dict(jobs)
        self.start_tools = dict(start_tools)
        self._restarts = set(restarts)
        self._always = list(self.tools)  # the agent's own tools, offered at every step
        self._offered: set[str] = set()  # the step tools offered now
        # What the LLM was last told to ask, with the tool that takes the answer. A result that does not
        # move the form on (a test question, a step pressed again) repeats it: told only "follow the last
        # instructions", the 4B model lost the step asked two turns before (2026-12-01).
        self._current = ""
        self._asked_turn = 0  # the caller's turn in which the current question was asked
        # Words that may answer more than the question they came with (2026-12-14: "address Model Town aur
        # time 1 baje" changed only the address; "Ali Raza ke liye kal 11:30 Johar Town CBC cash" filled
        # only the test): each request's opening line, and the turn in which a request started or an
        # answer was changed, whose words then go with each step asked in it
        self._opening: dict[str, str] = {}
        self._open_turn = -1
        # Requests the caller asked for with another, not started yet: offered once the other is done
        self.also_asked: list[str] = []

    @property
    def state(self) -> Any:
        return self.session.userdata

    @property
    def form(self) -> Form:
        """The active job's answers."""
        return self.state.forms[self.state.active]

    async def _step(self, notes: list[str]) -> Step:
        """The active job's next step; notes for the LLM go to `notes`."""
        raise NotImplementedError

    async def switch(self, job: str, first: Callable[[], Awaitable[str]] | None = None) -> str:
        """Make `job` the active one and ask its next step; `first` (taking details the caller gave when
        asking for the job) runs instead of asking."""
        state = self.state
        if state.active == job and self._offered:  # a small model may press it again
            opened = (
                f"{self.jobs[job].capitalize()} is already open: do not call {self.start_tools[job]} again."
            )
            # 2026-12-11: pressed again with a test at the open bookings' question, it only asked that
            # question again, and the 9B model then asked the phone question, long answered
            return f"{opened} {await first()}" if first else f"{opened} {self.again()}"
        kept = state.active if state.active not in (None, job) and state.forms.get(state.active) else None
        if not state.forms.get(job) and state.heard:
            self._opening[job] = state.heard[-1]
        self.words_may_answer()
        state.active = job
        state.forms.setdefault(job, {})
        lead = f"The caller's request about {self.jobs[kept]} is kept for later. " if kept else ""
        return lead + await (first() if first else self.next_step())

    async def next_step(self) -> str:
        """Work out the next step, offer only its tools, and say what to do."""
        notes: list[str] = []
        step = await self._step(notes)
        await self.offer(step.tools, step.say)
        return " ".join([*notes, step.say]).strip()

    async def offer(self, tools: Sequence[FunctionTool], say: str) -> None:
        """Offer a step's tools; `say` is what the LLM is told to ask with them.

        LiveKit's update_tools takes out of the chat every call (and its result) of a tool no longer
        offered, so each step's tool call vanished once the step was over: the LLM then saw itself asking
        every question with no tool and went on that way, asking and "saving" by itself (2026-12-02).
        The chat is kept whole: only what update_tools adds (its note of the change) joins it.
        """
        history = self.chat_ctx.copy()
        # Not the open request's own start tool (2026-12-11): told "nayi booking kar dein" at the question
        # whether to add the test to an open booking or make a new one, the 9B model pressed
        # start_home_sampling again instead of the question's choose_booking('new')
        own = None if self.state.active in self._restarts else self.start_tools.get(self.state.active)
        await self.update_tools([tool for tool in self._always if tool.id != own] + list(tools))
        known = {item.id for item in history.items}
        history.insert([item for item in self.chat_ctx.items if item.id not in known])
        await self.update_chat_ctx(history, exclude_invalid_function_calls=False)
        self._offered = {tool.id for tool in tools}
        self._current = say
        self._asked_turn = self.state.turns

    @property
    def current(self) -> str:
        """The question the caller is being asked now, as the LLM was told it (with its tool)."""
        return self._current

    def offers(self, tool_id: str) -> bool:
        """Whether the current step offers the tool."""
        return tool_id in self._offered

    async def press(self, tool_id: str, **arguments: Any) -> str:
        """Call a tool offered now, as if the LLM had (a start tool pressed for what the step's own tool
        takes)."""
        tool = next(tool for tool in self.tools if isinstance(tool, FunctionTool) and tool.id == tool_id)
        return await tool(**arguments)

    def heard_since_asked(self) -> list[str]:
        """What the caller said since the current question was asked, one line a turn (the tools check
        their values against it); for a question asked in this turn, the words that may already answer
        it (`may_answer`)."""
        return list(self.state.heard[self._asked_turn :]) or self.may_answer()

    def words_may_answer(self) -> None:
        """The caller's words in this turn may answer the next questions too (a request started, an
        answer changed)."""
        self._open_turn = self.state.turns

    def may_answer(self) -> list[str]:
        """The caller's words that may answer the question asked now: the request's opening line when it
        said more than what it wants, and this turn's words when they started a request or changed an
        answer."""
        state = self.state
        lines = []
        opening = self._opening.get(state.active)
        if opening and len(opening.split()) >= MANY_WORDS and state.heard[-1:] != [opening]:
            lines.append(opening)
        if self._open_turn == state.turns and state.heard:
            lines.append(state.heard[-1])
        return lines

    # -- a reply with no tool, asked again (2026-12-11)

    def _tool_nudge(self) -> str | None:
        """What to tell the LLM when its first answer to the caller's words called no tool; None: the
        answer stands. The subclass words it."""
        return None

    def _reply_nudge(self, reply: str) -> str | None:
        """What to tell the LLM when its reply (with no tool) is not fit to be said, e.g. in the wrong
        script; None: it stands. The subclass words it."""
        return None

    async def llm_node(
        self, chat_ctx: llm.ChatContext, tools: list[llm.Tool], model_settings: ModelSettings
    ) -> AsyncIterator[llm.ChatChunk | str]:
        """The LLM's answer; when it answers the caller's words without calling any tool, it is asked once
        more with `_tool_nudge`, and the second answer is used if it calls one.

        The small models often answer a step themselves and say it is done ("noted", "booked"): the 9B
        model with thinking off called a tool in 1 turn of 9 and later called the tool a turn late
        (2026-12-11). Ollama ignores tool_choice ("required" changed nothing), so the first answer is held
        back (a turn's reply is spoken only once the turn ends) and replaced if the second calls a tool.
        Only the first answer to the caller's words: after a tool, the reply speaks its result.

        Every answer is held back so: a failed request is asked once more (FAILED), and a reply that
        `_reply_nudge` finds unfit (the wrong script) is asked for again and replaced if the new one fits.
        """
        try:
            first = await self._answer(chat_ctx, tools, model_settings)
        except APIError:  # once more, worded a little otherwise: the same request fails the same way
            self.state.tell("asked_again", why="llm_failed")
            first = await self._answer(chat_ctx, tools, model_settings, FAILED)
        nudge = self._tool_nudge() if tools and _caller_spoke_last(chat_ctx) else None
        if nudge is not None and not _calls_tool(first):
            second = await self._answer(chat_ctx, tools, model_settings, nudge, keep=first)
            used = _calls_tool(second)
            # on the screens and in the call log: how often it is asked again, and whether it helped
            self.state.tell("asked_again", tool_called=used)
            first = second if used else first
        if not _calls_tool(first) and (fix := self._reply_nudge(_text(first))) is not None:
            second = await self._answer(chat_ctx, tools, model_settings, fix, keep=first)
            fixed = _calls_tool(second) or self._reply_nudge(_text(second)) is None
            self.state.tell("asked_again", why="reply", fixed=fixed)
            first = second if fixed else first
        for chunk in first:
            yield chunk

    async def _answer(
        self,
        chat_ctx: llm.ChatContext,
        tools: list[llm.Tool],
        model_settings: ModelSettings,
        note: str | None = None,
        keep: list[Any] | None = None,
    ) -> list[Any]:
        """The LLM's whole answer, with `note` added to the chat; with `keep`, a failure gives that answer
        instead (an answer to keep is better than none)."""
        if note is not None:
            chat_ctx = chat_ctx.copy()
            chat_ctx.add_message(role="system", content=note)
        try:
            return [chunk async for chunk in Agent.default.llm_node(self, chat_ctx, tools, model_settings)]
        except APIError:
            if keep is None:
                raise
            return keep

    def again(self) -> str:
        """For a tool's result that does not move the form on: the current question, asked again."""
        return f"Then ask the current question again: {self._current}" if self._current else NO_STEP

    def stale(self, tool_id: str) -> str | None:
        """Refuse a step's tool once its step is over: in the reply right after a tool, LiveKit still offers
        the tools from before it."""
        return None if tool_id in self._offered else f"{STALE} {self.again()}"

    def finish(self, job: str, notes: list[str]) -> Step:
        """Close the job; offer the newest half-done one, if any."""
        state = self.state
        state.forms.pop(job, None)
        self._opening.pop(job, None)
        state.active = None
        waiting = [other for other, answers in state.forms.items() if answers]
        self.also_asked = [other for other in self.also_asked if other != job and other not in state.forms]
        if waiting:
            other = waiting[-1]
            answers = self._progress(other) or "just started"
            left = f"The caller left a request about {self.jobs[other]} half done ({answers})."
        elif self.also_asked:
            other = self.also_asked.pop(0)
            left = f"Earlier in the call the caller also asked for {self.jobs[other]}."
        else:
            return Step(ANYTHING_ELSE)
        return Step(
            f"{left} Ask if they want to go on with it now{self._back_example(other)}; if they do, call "
            f"{self.start_tools[other]}; if they do not, ask how else you can help. {DONE}"
        )

    def _back_example(self, job: str) -> str:
        """How to offer a request back, for the subclass to word (e.g. an example in the caller's
        language); it follows "Ask if they want to go on with it now"."""
        return ""

    def _progress(self, job: str) -> str:
        """A job's answers so far, as told to the LLM."""
        return ", ".join(f"{key}: {value}" for key, value in self.state.forms[job].items())


def _caller_spoke_last(chat_ctx: llm.ChatContext) -> bool:
    """Whether the LLM is to answer the caller's words (not a tool's result)."""
    for item in reversed(chat_ctx.items):
        if item.type not in ANSWERED or (item.type == "message" and item.role in ("system", "developer")):
            continue
        return item.type == "message" and item.role == "user"
    return False


def _text(chunks: list[Any]) -> str:
    """The words of an answer."""
    return "".join(
        chunk
        if isinstance(chunk, str)
        else (chunk.delta.content or "")
        if isinstance(chunk, llm.ChatChunk) and chunk.delta
        else ""
        for chunk in chunks
    )


def _calls_tool(chunks: list[Any]) -> bool:
    return any(
        isinstance(chunk, llm.ChatChunk) and chunk.delta and chunk.delta.tool_calls for chunk in chunks
    )
