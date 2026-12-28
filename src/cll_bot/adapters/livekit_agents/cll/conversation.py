"""CLL's jobs behind the Conversation port, on the forms design (ADAPTER_CONVERSATION=cll_forms).

The container builds the ports the class `needs` (their own ADAPTER_<PORT>: Postgres knowledge and
request store, Fleet patients and home sampling) and passes them in; the conversation closes them.
`JOBS` lists the forms the agent offers.
"""

from __future__ import annotations

from typing import Any, ClassVar, Self

from livekit.agents import Agent

from cll_bot.adapters.livekit_agents.cll.agent import CllFormsAgent, new_call
from cll_bot.adapters.livekit_agents.cll.jobs.cancel_booking import CancelBooking
from cll_bot.adapters.livekit_agents.cll.jobs.doctor import DoctorAppointment
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling import HomeSampling
from cll_bot.adapters.livekit_agents.cll.jobs.update_booking import UpdateBooking
from cll_bot.adapters.livekit_agents.cll.services import CllServices
from cll_bot.adapters.livekit_agents.config import TurnConfig
from cll_bot.adapters.livekit_agents.conversation import AgentConversation
from cll_bot.adapters.livekit_agents.model import AgentLlm

JOBS = (HomeSampling, UpdateBooking, CancelBooking, DoctorAppointment)


class CllFormsConversation(AgentConversation):
    """Each call gets the forms agent and its state, on the lab's data."""

    needs: ClassVar[tuple[str, ...]] = ("knowledge", "patients", "home_sampling", "requests")

    def __init__(self, services: CllServices, model: AgentLlm, turns: TurnConfig) -> None:
        super().__init__(lambda caller: new_call(JOBS, services, caller), model, turns)
        self.owned.append(services)

    @classmethod
    def with_llm(cls, model: AgentLlm, turns: TurnConfig, **ports: Any) -> Self:
        return cls(CllServices(**ports), model, turns)

    async def _ending(self, call_id: str, agent: Agent) -> None:
        """A booking the caller said yes to is kept when they hang up before its last questions."""
        if isinstance(agent, CllFormsAgent) and (kept := await agent.keep_confirmed()):
            self._tell(call_id, "kept_at_end", note=kept)
