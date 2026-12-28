"""What the user's chat of 2026-12-10 found: a booking said yes to is kept when the call ends before its
last questions; tests named together that each match several are asked one after the other; what the bot
has no data for, it says it does not know."""

from __future__ import annotations

import asyncio

from agent_calls import TURN_S, every, last, outputs, run
from cll_calls import START_HOME, TO_READ_BACK, TO_TESTS, YES, made
from cll_fakes import CALLER
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.prompts import common

GOODBYE = [("nh shukriya", [tool("end_call", reason="the caller is done"), text("Allah hafiz.")])]


async def test_a_booking_said_yes_to_is_kept_when_the_model_ends_the_call_at_the_payment(make):
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, YES, GOODBYE)

    await run(conversation, said, CALLER)

    [(job, _, data)] = fakes["requests"].saved
    assert job == "home_sampling" and data["payment"] is None and data["remark"] is None
    told = outputs(log, "end_call")[0]
    assert told.startswith("The home sampling is booked, reference number") and "say goodbye" in told
    assert last(log, "bot")["events"] == ["hangup"]


async def test_a_booking_said_yes_to_is_kept_when_the_caller_hangs_up(make):
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, YES)
    await run(conversation, said, CALLER)

    await asyncio.wait_for(conversation.end_call("c1"), TURN_S)

    assert len(fakes["requests"].saved) == 1
    assert "booked, reference number" in every(log, "kept_at_end")[0]["note"]


async def test_nothing_is_kept_before_the_callers_yes(make):
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, GOODBYE)

    await run(conversation, said, CALLER)
    await asyncio.wait_for(conversation.end_call("c1"), TURN_S)

    assert fakes["requests"].saved == [] and every(log, "kept_at_end") == []


def two(words: str, *tests: str, reply: str = "?") -> list:
    return [(words, [tool("add_tests", tests=list(tests)), text(reply)])]


async def test_two_tests_to_choose_from_are_asked_one_after_the_other(make):
    named = two("vitamin aur thyroid", "vitamin", "thyroid")
    conversation, said, _, log, _ = made(
        make, START_HOME, TO_TESTS, named, two("D wala", "Vitamin D Total"), two("profile", "Thyroid Profile")
    )

    await run(conversation, said, CALLER)

    asked, second, done = outputs(log, "add_tests")
    assert "'vitamin' could be one of" in asked and "'thyroid' could be one of" in asked
    assert second.startswith("Added Vitamin D Total") and "'thyroid', which is still to be chosen" in second
    assert "discount card" not in second and "discount card" in done
    tests = last(log, "bot")["state"]["forms"]["home_sampling"]["tests"]
    assert [test["name"] for test in tests] == ["Vitamin D Total", "Thyroid Profile"]


async def test_none_of_the_options_wanted_leaves_the_test_out(make):
    turns = (
        two("vitamin aur thyroid", "vitamin", "thyroid"),
        two("D wala", "Vitamin D Total"),
        two("koi nahi"),
    )
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, *turns)

    await run(conversation, said, CALLER)

    left = outputs(log, "add_tests")[-1]
    assert left.startswith("None of the tests asked about for thyroid is added") and "discount card" in left


async def test_what_the_bot_has_no_data_for_it_says_it_does_not_know(make):
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, two("CBC", "CBC"))

    await run(conversation, said, CALLER)

    card_step = outputs(log, "add_tests")[0]
    assert "Which cards the lab has is not known here" in card_step and common.NOT_KNOWN_URDU in card_step
    assert common.NOT_KNOWN in common.GUARDRAILS
