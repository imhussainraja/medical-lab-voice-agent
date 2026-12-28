"""What every CLL job (one form: home sampling, doctor appointment, ...) gives the agent.

A job says what the LLM is told about it (its title, what callers book, its line in the instructions),
gives its start tool, lists its answers in the order they are asked and which answers depend on which,
and works out its next step. The agent (cll/agent.py) knows only the list of jobs: a new form is a new
job module, its wording module and one entry in that list.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, ClassVar

from livekit.agents import FunctionTool
from pydantic import Field

from cll_bot.adapters.livekit_agents.form_agent import Form, Step

if TYPE_CHECKING:
    from cll_bot.adapters.livekit_agents.cll.agent import CllFormsAgent
    from cll_bot.adapters.livekit_agents.cll.services import CllServices
    from cll_bot.adapters.livekit_agents.cll.state import CllFormsState


def enum_of(values: list[str], description: str) -> Any:
    """A tool argument that must be one of `values`."""
    return Field(description=description, json_schema_extra={"enum": values})


class Job:
    key: ClassVar[str]  # the job's name in the call state, e.g. "home_sampling"
    title: ClassVar[str]  # told when the request is kept or left half done: "a home sampling booking"
    urdu: ClassVar[str]  # the same in Urdu, when it is offered back
    offered: ClassVar[str]  # in the instructions: "Callers phone to book <offered>"
    wanted: ClassVar[str]  # in the instructions: "When the caller wants <wanted>, call <start_tool>"
    service: ClassVar[str]  # what the job is, in the instructions
    start_tool: ClassVar[str]  # the name of the tool start() gives
    answers: ClassVar[tuple[str, ...]]  # in the order they are asked
    depends: ClassVar[Mapping[str, tuple[str, ...]]] = {}  # changing an answer clears these too
    booking: ClassVar[tuple[str, str]]  # what the patient's name is asked for: in English, in Urdu
    carries: ClassVar[tuple[str, ...]] = ()  # answers carried over from earlier in the call (shared.py)
    # Whether the number finds a booking made before (change, cancel) rather than goes on a new one: the
    # phone question differs (the user, 2026-12-02: a cancel was asked "یہی نمبر لکھ دوں؟")
    finds_booking: ClassVar[bool] = False
    # Whether its start tool stays on offer while it is open: it takes a change of what the request is
    # about (another doctor); otherwise the open request's own start tool is not offered (form_agent.py)
    restarts: ClassVar[bool] = False
    # Words that ask for this request ("doctor", "cancel"), to tell which request a caller's words ask
    # for when they name two or another than the open one; the lower `named_rank` is looked for first
    # (2026-12-14: "pehle doctor wala khatam karo" dropped the home sampling with stop_request)
    named_by: ClassVar[frozenset[str]] = frozenset()
    named_rank: ClassVar[int] = 9

    def __init__(self, agent: CllFormsAgent) -> None:
        self.agent = agent

    def start(self) -> FunctionTool:
        """The tool that starts or resumes the job; it takes what the caller said in the same breath."""
        raise NotImplementedError

    async def step(self, notes: list[str]) -> Step:
        """The next step; notes for the LLM go to `notes`."""
        raise NotImplementedError

    def lasting_tools(self) -> tuple[FunctionTool, ...]:
        """Tools offered at every step of the job, besides change_detail."""
        return ()

    async def keep_confirmed(self) -> str:
        """The call is ending after the caller's yes to the request but before its last questions: keep
        it as it is (a note for the LLM), or "" when the job has nothing to keep."""
        return ""

    async def dropped(self) -> str | None:
        """The caller no longer wants this request (stop_request): what to tell when another request takes
        over in its place (its step asked); None when it is simply dropped."""
        return None

    def on_change(self, detail: str) -> None:
        """The caller is changing an answer with change_detail; it and its `depends` are already cleared."""

    def shown(self, answer: str, value: Any) -> str:
        """An answer as told to the LLM when the job is left half done."""
        return str(value)

    @property
    def form(self) -> Form:
        return self.agent.form

    @property
    def state(self) -> CllFormsState:
        return self.agent.state

    @property
    def services(self) -> CllServices:
        return self.state.services
