"""Replies that answer nothing asked, at any point of a call: words that said nothing (noise, a cut-off
line, a sound alone) or a detail the caller will not give. The tool is one of the agent's own, offered at
every step, and notes nothing; the code counts what the LLM cannot (prompts/off_script.py): noise in a
row ends the call at the third, a second refusal in a request drops it."""

# No `from __future__ import annotations`: LiveKit reads the tool's type hints at runtime.

from typing import TYPE_CHECKING, Annotated

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs.base import enum_of
from cll_bot.adapters.livekit_agents.cll.prompts import off_script as wording
from cll_bot.adapters.livekit_agents.form_agent import NO_STEP
from cll_bot.adapters.livekit_agents.tools import ask_once

if TYPE_CHECKING:
    from cll_bot.adapters.livekit_agents.cll.agent import CllFormsAgent

KINDS = [wording.UNCLEAR, wording.REFUSES, wording.CONFUSED, wording.QUESTION, wording.UPSET]


def off_script_tool(agent: "CllFormsAgent") -> FunctionTool:
    @function_tool(name=wording.TOOL)
    async def off_script(
        kind: Annotated[str, enum_of(KINDS, "Which of the five the reply is")],
        caller_said: str,
    ) -> str:
        """Call when the caller's reply does not answer the question asked:
        'unclear' when nothing with a meaning came through: noise, a sound alone (e.g. "hmm", "aa") or
        cut off; words with a meaning are never 'unclear'.
        'refuses' when they will not give what was asked (e.g. "naam nahi batana", "number nahi dunga").
        'confused' when they say they did not understand you (e.g. "samajh nahi aayi", "kya matlab").
        'question' when they ask something no other tool answers (e.g. when the report comes, a discount,
        whether another address of theirs is saved); a question about a test goes to test_info, about
        their request so far to request_so_far.
        'upset' when they are angry, complain or are rude (e.g. "kya bakwas hai", "tum log kuch nahi
        karte").
        If they no longer want the request at all, call stop_request instead. A real answer in any words
        or spelling, however short ('g', 'isi wala'), goes to its question's tool.

        Args:
            caller_said (str): The caller's words, as they came through
        """
        agent.not_an_answer()
        said = agent.state.heard[-1:]
        if kind == wording.QUESTION and not heard.asks_about(said) and heard.says_no(said):
            kind = wording.REFUSES  # 2026-12-11: "me marezz or test ka name nh btana chahta ho" (4B, 3 of 3)
        if kind == wording.REFUSES:
            return await _refused(agent)
        if kind == wording.UPSET:
            return wording.upset(agent.current)
        if kind == wording.CONFUSED:
            return wording.confused(agent.current) if agent.current else NO_STEP
        if kind == wording.QUESTION:
            if agent.state.active and agent.current:
                return wording.question(agent.current)
            return f"{wording.question('')} {NO_STEP}"
        return await _unclear(agent)

    return off_script


async def _unclear(agent: "CllFormsAgent") -> str:
    state = agent.state
    last_turn, in_a_row = state.unclear
    if last_turn != state.turns:  # pressed again in the same turn: counted once
        in_a_row = in_a_row + 1 if last_turn == state.turns - 1 else 1
        state.unclear = (state.turns, in_a_row)
    if in_a_row < wording.ENDS_AFTER:
        return wording.unclear(in_a_row, agent.again())
    kept = await agent.keep_confirmed() if "hangup" not in state.asked else ""
    return " ".join(filter(None, [kept, ask_once(state, "hangup", wording.ENDING)]))


async def _refused(agent: "CllFormsAgent") -> str:
    state = agent.state
    if state.active is None or not agent.current:
        return f"{wording.NOTHING_ASKED} {NO_STEP}"
    job, times = state.refused
    if job != state.active:  # a refusal in another request does not count for this one
        times = 0
    if times:
        return await agent.drop(wording.REFUSED_AGAIN)
    state.refused = (state.active, 1)
    return wording.refused(agent.current)
