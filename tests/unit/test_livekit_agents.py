"""The Conversation port run by LiveKit Agents (the forms agent on fake lab data), with a scripted LLM."""

from __future__ import annotations

import asyncio

from agent_calls import TURN_S, last, names, offered, outputs
from cll_calls import ALWAYS
from cll_fakes import CALLER
from livekit.agents import llm
from scripted_llm import failure, text, tool

from cll_bot.adapters.livekit_agents.cll.prompts.common import WELCOME
from cll_bot.adapters.livekit_agents.conversation import APOLOGY
from cll_bot.adapters.livekit_agents.model import INSTRUCTION, system_first
from cll_bot.adapters.livekit_agents.tools import ALREADY_ASKED, CALL_ENDING


class Closable:
    closed = False

    async def close(self) -> None:
        self.closed = True


async def test_the_agent_greets_first_with_a_fixed_welcome_and_no_llm_request(make):
    conversation, chat, log = make()

    result = await asyncio.wait_for(conversation.start_call("c1", CALLER), TURN_S)

    assert result.reply == WELCOME and result.events == []
    assert chat.requests == []  # no tool can be pressed before the caller speaks
    assert names(log) == ["start", "handoff", "bot"]
    assert last(log, "handoff") == {"old": None, "new": "cll_forms_agent"}
    assert last(log, "bot")["agent"] == "cll_forms_agent"
    assert CALLER in last(log, "start")["private"]


async def test_a_turn_offers_the_tools_in_a_request_qwen_accepts(make):
    conversation, chat, _ = make(text("Ji, farmaiye?"))
    await asyncio.wait_for(conversation.start_call("c1", CALLER), TURN_S)

    await asyncio.wait_for(conversation.handle_turn("c1", "hello"), TURN_S)

    request = chat.requests[0]
    assert offered(request) == ALWAYS
    assert request["chat_template_kwargs"] == {"enable_thinking": False}  # Qwen3.5 must not think first
    assert request["model"] == "Qwen/Qwen3.5-4B"
    # Qwen3.5's template: one system message, first, and a user message
    roles = [message["role"] for message in request["messages"]]
    assert roles[0] == "system" and "system" not in roles[1:] and "user" in roles
    assert {"role": "assistant", "content": WELCOME}.items() <= request["messages"][1].items()


def test_system_first_keeps_the_first_system_message_and_marks_the_rest():
    chat = llm.ChatContext()
    chat.add_message(role="system", content="You are the lab's receptionist.")
    chat.add_message(role="user", content="mujhe CBC karwana hai")
    chat.add_message(role="system", content="Ask for the patient's full name.")

    messages = system_first(chat).items

    assert [(m.role, m.text_content) for m in messages] == [
        ("system", "You are the lab's receptionist."),
        ("user", "mujhe CBC karwana hai"),
        ("user", INSTRUCTION + "Ask for the patient's full name."),
    ]
    assert len(chat.items) == 3 and chat.items[2].role == "system"  # the session's own chat is unchanged


def test_system_first_adds_a_user_message_when_there_is_none():
    chat = llm.ChatContext()
    chat.add_message(role="system", content="You are the lab's receptionist.")

    assert [m.role for m in system_first(chat).items] == ["system", "user"]


async def test_end_call_asks_for_a_hangup_and_the_llm_says_goodbye(make):
    conversation, _, log = make(tool("end_call", reason="done"), text("Allah hafiz!"))
    await asyncio.wait_for(conversation.start_call("c1", None), TURN_S)

    result = await asyncio.wait_for(conversation.handle_turn("c1", "bas shukriya, Allah hafiz"), TURN_S)

    assert result.reply == "Allah hafiz!"
    assert [event.kind for event in result.events] == ["hangup"]
    assert names(log)[-4:] == ["caller", "tool_call", "tool_output", "bot"]
    assert last(log, "tool_call")["name"] == "end_call"
    assert last(log, "bot")["events"] == ["hangup"]


async def test_transfer_asks_for_a_transfer(make):
    conversation, _, _ = make(tool("transfer_to_human", reason="wants a person"), text("Line par rahiye."))
    await asyncio.wait_for(conversation.start_call("c1", None), TURN_S)

    result = await asyncio.wait_for(conversation.handle_turn("c1", "kisi insaan se baat karwa dein"), TURN_S)

    assert [event.kind for event in result.events] == ["transfer"]


async def test_transfer_and_end_call_are_asked_for_once_a_call(make):
    # Seen on the Space (2026-11-24): transfer_to_human and end_call pressed in turn, six times.
    conversation, _, log = make(
        tool("transfer_to_human", reason="wants a person"),
        tool("transfer_to_human", reason="wants a person"),
        text("Line par rahiye."),
        tool("end_call", reason="done"),
        tool("transfer_to_human", reason="wants a person"),
        tool("end_call", reason="done"),
        text("Allah hafiz!"),
    )
    await asyncio.wait_for(conversation.start_call("c1", None), TURN_S)

    transfer = await asyncio.wait_for(
        conversation.handle_turn("c1", "kisi insaan se baat karwa dein"), TURN_S
    )
    hangup = await asyncio.wait_for(conversation.handle_turn("c1", "acha, Allah hafiz"), TURN_S)

    assert [event.kind for event in transfer.events] == ["transfer"]
    assert [event.kind for event in hangup.events] == ["hangup"]
    assert outputs(log, "transfer_to_human")[1].startswith(ALREADY_ASKED)
    assert outputs(log, "transfer_to_human")[2] == CALL_ENDING
    assert outputs(log, "end_call")[1] == CALL_ENDING
    assert hangup.reply == "Allah hafiz!"


async def test_a_failing_llm_gives_an_apology_and_the_call_goes_on(make):
    # A failed request is asked once more, and fails again here; the answer with no tool is asked once
    # more (form_agent.py llm_node); with no tool again, it stands
    conversation, _, log = make(failure(), failure(), text("Main kya madad karoon?"), text("Kya madad?"))
    await asyncio.wait_for(conversation.start_call("c1", None), TURN_S)

    failed = await asyncio.wait_for(conversation.handle_turn("c1", "hello?"), TURN_S)
    again = await asyncio.wait_for(conversation.handle_turn("c1", "hello?"), TURN_S)

    assert failed.reply == APOLOGY
    assert "error" in names(log)
    assert again.reply == "Main kya madad karoon?"


async def test_a_failed_llm_request_is_asked_once_more(make):
    # 2026-12-14: Ollama answered 500 ("XML syntax error") on a malformed tool call; the same request
    # failed the same way, and the caller heard the apology
    conversation, _, log = make(failure(), text("Main kya madad karoon?"), text("Kya madad?"))
    await asyncio.wait_for(conversation.start_call("c1", None), TURN_S)

    turn = await asyncio.wait_for(conversation.handle_turn("c1", "hello?"), TURN_S)

    assert turn.reply == "Main kya madad karoon?"
    assert "error" not in names(log)


async def test_ending_a_call_tells_the_listeners_and_closing_closes_what_it_owns(make):
    conversation, _, log = make()
    sink = Closable()
    conversation.owned.append(sink)
    await asyncio.wait_for(conversation.start_call("c1", None), TURN_S)

    await conversation.end_call("c1")
    await conversation.end_call("c1")  # a second end is ignored
    await conversation.close()

    assert names(log)[-1] == "end" and names(log).count("end") == 1
    assert sink.closed
