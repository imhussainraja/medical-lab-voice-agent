"""Questions about the lab's tests, answered from the test list (prompts/info.py), at any point of a
call: the tool is one of the agent's own, offered at every step."""

# No `from __future__ import annotations`: LiveKit reads the tool's type hints at runtime.

from typing import TYPE_CHECKING

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import info as wording
from cll_bot.adapters.livekit_agents.cll.services.lab_tests import TEST_INFO

if TYPE_CHECKING:
    from cll_bot.adapters.livekit_agents.cll.agent import CllFormsAgent


def info_tool(agent: "CllFormsAgent") -> FunctionTool:
    @function_tool(name=wording.TOOL)
    async def test_info(test: str) -> str:
        """Call when the caller asks what a test is for, how to prepare for it or whether fasting is
        needed, every time they ask, also about a test already explained; never answer such a question
        yourself, not even by repeating an earlier answer. Not when they only name a test they want done
        (e.g. "mny total rbc ka", "lipid profile karwana hai"): that is a booking (start_home_sampling,
        or add_tests in one). Not for when the report comes or anything else about the lab: off_script.

        Args:
            test (str): The test's name as the caller said it, every word of it, without the word "test",
                e.g. "total RBC"
        """
        state = agent.state
        # A test named with no question is wanted done; not an answer to "which one?" asked by this tool
        # just before ("CBC kya hota hai?", then "dengue wala")
        answers_which = agent.info_asked_which == state.turns - 1
        if not answers_which and not heard.asks_about(state.heard[-1:]):
            return wording.wanted_done(test, adding=agent.offers("add_tests"))
        services = state.services
        found = await services.find_test(test)
        if question := common.resolve_note(found, "test", test, wording.TOOL):
            agent.info_asked_which = state.turns
            return f"{question} {wording.WHICH}"
        chosen = found.candidates[0]
        facts = await services.test_facts(chosen.id, TEST_INFO)
        return wording.about_test(chosen.name, facts, agent.again() if agent.state.active else None)

    return test_info
