"""Helpers for tests of the LiveKit agents conversations: build one on a scripted LLM, run a call, read
its events."""

from __future__ import annotations

import asyncio
from typing import Any

from scripted_llm import Answer, ScriptedChat, text

from cll_bot.adapters.livekit_agents.config import AgentLlmConfig, TurnConfig
from cll_bot.adapters.livekit_agents.conversation import AgentConversation
from cll_bot.adapters.livekit_agents.model import AgentLlm
from cll_bot.adapters.memory.call_log import MemoryCallLog

TURN_S = 15  # a stuck run fails the test instead of hanging it

Made = tuple[AgentConversation, ScriptedChat, MemoryCallLog]
Turns = list[tuple[str, list[Answer]]]  # what the caller says in each turn, and the LLM's answers in it


def build(conversation: type[AgentConversation], *answers: Answer, **ports: Any) -> Made:
    """A conversation of the given kind on a scripted LLM, with a call log in memory as its listener;
    `ports` are the other ports the kind needs."""
    chat = ScriptedChat(*answers)
    config = AgentLlmConfig(base_url="http://llm.test/v1", max_retry=0, timeout_s=5)
    turns = TurnConfig(settle_s=0.2, max_turn_s=TURN_S - 2)
    made = conversation.with_llm(AgentLlm(config, chat.transport()), turns, **ports)
    log = MemoryCallLog()
    made.listeners.append(log.record)
    return made, chat, log


def script(*parts: Turns, greeting: bool = True) -> tuple[list[str], list[Answer]]:
    """The caller's words and the LLM's answers of a call made of `parts`, after the LLM's greeting
    (`greeting=False`: the agent greets without the LLM)."""
    turns = [turn for part in parts for turn in part]
    first = [text("Welcome!")] if greeting else []
    return [said for said, _ in turns], first + [answer for _, answers in turns for answer in answers]


async def run(conversation: AgentConversation, said: list[str], caller: str | None = None) -> None:
    """One call: the greeting, then a turn for each of the caller's words."""
    await asyncio.wait_for(conversation.start_call("c1", caller), TURN_S)
    for words in said:
        await asyncio.wait_for(conversation.handle_turn("c1", words), TURN_S)


def names(log: MemoryCallLog) -> list[str]:
    return [event for _, event, _ in log.events]


def every(log: MemoryCallLog, event: str) -> list[dict[str, Any]]:
    return [details for _, name, details in log.events if name == event]


def last(log: MemoryCallLog, event: str) -> dict[str, Any]:
    return every(log, event)[-1]


def outputs(log: MemoryCallLog, tool_name: str) -> list[str]:
    """What each call of the tool returned to the LLM."""
    return [details["output"] for details in every(log, "tool_output") if details["name"] == tool_name]


def offered(request: dict[str, Any]) -> set[str]:
    """The names of the tools a request to the LLM offered."""
    return {spec["function"]["name"] for spec in request.get("tools", [])}
