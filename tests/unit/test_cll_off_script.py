"""Replies that answer nothing asked (the user, 2026-12-10): off_script notes nothing; words that said
nothing are counted in a row and the third ends the call; a refused detail is explained, and a second
refusal in the request drops it."""

from __future__ import annotations

from agent_calls import last, outputs, run
from cll_calls import CBC, OWN_NUMBER, START_HOME, TO_TESTS, made
from cll_fakes import CALLER
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as home_wording
from cll_bot.adapters.livekit_agents.cll.prompts import off_script as wording
from cll_bot.adapters.livekit_agents.form_agent import ANYTHING_ELSE


def noise(words: str = "hmm") -> list:
    return [(words, [tool("off_script", kind="unclear", caller_said=words), text("Maazrat, dobara?")])]


def refusal(words: str = "nahi batana") -> list:
    return [
        (words, [tool("off_script", kind="refuses", caller_said=words), text("Zaroori hai, jari rakhein?")])
    ]


def forms(log) -> dict:
    return last(log, "bot")["state"]["forms"]


async def test_noise_notes_nothing_and_asks_the_question_again(make):
    conversation, said, _, log, _ = made(make, START_HOME, noise())

    await run(conversation, said, CALLER)

    [output] = outputs(log, "off_script")
    assert wording.SAY_AGAIN in output and "ask the current question again" in output
    assert "phone" not in forms(log)["home_sampling"]  # "hmm" is no yes
    assert last(log, "bot")["events"] == []


async def test_the_second_noise_in_a_row_asks_for_a_quieter_place_and_the_third_ends_the_call(make):
    conversation, said, _, log, _ = made(make, START_HOME, noise(), noise("aa"), noise("..."))

    await run(conversation, said, CALLER)

    first, second, third = outputs(log, "off_script")
    assert wording.SAY_AGAIN in first and wording.QUIETER in second
    assert third == wording.ENDING
    assert last(log, "bot")["events"] == ["hangup"]


async def test_an_answer_in_between_starts_the_count_again(make):
    conversation, said, _, log, _ = made(make, START_HOME, noise(), noise(), OWN_NUMBER, noise())

    await run(conversation, said, CALLER)

    assert [wording.SAY_AGAIN in output for output in outputs(log, "off_script")] == [True, False, True]
    assert last(log, "bot")["events"] == []


async def test_noise_pressed_twice_in_one_turn_counts_once(make):
    words = "hmm"
    pressed = tool("off_script", kind="unclear", caller_said=words)
    conversation, said, _, log, _ = made(make, START_HOME, [(words, [pressed, pressed, text("?")])], noise())

    await run(conversation, said, CALLER)

    *_, after = outputs(log, "off_script")
    assert wording.QUIETER in after  # the next turn is the second, not the third
    assert last(log, "bot")["events"] == []


async def test_a_refusal_is_explained_and_the_question_asked_again_if_the_caller_goes_on(make):
    conversation, said, _, log, _ = made(make, START_HOME, refusal())

    await run(conversation, said, CALLER)

    [output] = outputs(log, "off_script")
    assert (
        wording.NEEDED in output and "ask the current question again" in output and "stop_request" in output
    )
    assert forms(log) == {"home_sampling": {}}  # nothing noted, the booking still open


async def test_a_second_refusal_in_the_request_drops_it(make):
    conversation, said, _, log, _ = made(make, START_HOME, refusal(), OWN_NUMBER, refusal("naam nahi batana"))

    await run(conversation, said, CALLER)

    *_, second = outputs(log, "off_script")
    assert second.startswith(wording.REFUSED_AGAIN) and ANYTHING_ELSE in second
    assert forms(log) == {}  # dropped: nothing saved


async def test_not_understood_asks_the_current_question_again_more_simply(make):
    words = "samajh nahi aayi"
    confused = [(words, [tool("off_script", kind="confused", caller_said=words), text("Maazrat, ...")])]
    conversation, said, _, log, _ = made(make, START_HOME, confused, noise())

    await run(conversation, said, CALLER)

    first, after = outputs(log, "off_script")
    assert first.startswith("The caller did not understand you.") and "simpler words" in first
    assert wording.SAY_AGAIN in after  # not counted as noise: the next noise is the first
    assert forms(log) == {"home_sampling": {}}


async def test_a_refusal_with_nothing_asked_needs_nothing(make):
    conversation, said, _, log, _ = made(make, refusal())

    await run(conversation, said, CALLER)

    [output] = outputs(log, "off_script")
    assert output.startswith(wording.NOTHING_ASKED)


async def test_asked_what_is_in_the_request_so_far_it_is_told_and_the_question_asked_again(make):
    asked = [("ab tak kya hai", [tool("request_so_far", question="ab tak kya hai"), text("Number ...")])]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, asked)

    await run(conversation, said, CALLER)

    [told] = outputs(log, "request_so_far")
    assert f"so far: phone: {CALLER}." in told and "ask the current question again" in told
    assert forms(log)["home_sampling"] == {"phone": CALLER}  # nothing changed


async def test_another_test_wanted_but_not_named_is_asked_which(make):
    unnamed = [("ek aur test add karo", [tool("add_tests", tests=[]), text("Kaun sa?")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, unnamed)

    await run(conversation, said, CALLER)

    asked = outputs(log, "add_tests")[-1]
    assert asked.startswith("Ask which other test") and home_wording.ASK_OTHER_TEST in asked
    assert "card" not in forms(log)["home_sampling"]  # the card question is still open


def test_the_instructions_and_steps_name_the_tool_and_the_negative_rule():
    assert wording.TOOL in common.GUARDRAILS and wording.TOOL in wording.ASKED
    assert "nh" in common.NEGATIVE
