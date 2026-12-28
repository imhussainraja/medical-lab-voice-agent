"""The caller's own words decide (the user, 2026-12-11: "these mistakes must not come again"), on a
scripted LLM and fake lab data: a value the caller never said is refused (cll/heard.py), a reply that
calls no tool is asked once more (form_agent.py llm_node), the open request's own start tool is not
offered, and a new booking chosen over an open one stays chosen."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from agent_calls import Turns, every, last, offered, outputs, run
from cll_calls import (
    ALWAYS,
    CBC,
    NO_CARD,
    OWN_NUMBER,
    PATIENT,
    START_HOME,
    TO_READ_BACK,
    TO_TESTS,
    TOMORROW,
    made,
)
from cll_fakes import CALLER
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.prompts import bookings as bookings_wording
from cll_bot.adapters.livekit_agents.cll.prompts import common, shared
from cll_bot.adapters.livekit_agents.cll.prompts import off_script as off_script_wording
from cll_bot.core.models import NewPatient

LATER = (date.today() + timedelta(days=2)).isoformat()
CBC_TEST = {"id": '["8"]', "name": "Blood C/E (Complete, CBC)", "rate": "900", "genders": "Male,Female"}
NOT_ON_NUMBER: Turns = [("Ahmed", [tool("record_patient", name="Ahmed"), text("Naya mareez?")])]


def booking() -> dict[str, Any]:
    """An open home sampling booking of the caller's patient Test Caller, with CBC."""
    return {
        "phone": CALLER,
        "patient": "Test Caller",
        "patient_details": "registered",
        "address": {"id": 7, "text": "House 1 DHA"},
        "tests": [CBC_TEST],
        "card": {"card": None, "percent": 0},
        "day": LATER,
        "time": {"id": 11, "text": "10:00 AM"},
        "confirmed": "haan",
        "payment": "cash",
        "remark": None,
    }


async def keep_open(fakes: dict[str, Any]) -> str:
    """The booking above, made in an earlier call: reference 1042."""
    return await fakes["requests"].save("home_sampling", "earlier", booking())


# -- a reply that calls no tool is asked once more


async def test_a_reply_with_no_tool_is_asked_again_and_the_tool_it_then_calls_is_used(make):
    # 2026-12-11: the 9B model with thinking off said "note kar liya" and called no tool
    noted: Turns = [
        ("isi number ko note kry", [text("Number note kar liya."), tool("record_phone", phone=CALLER)]),
    ]
    conversation, said, chat, log, _ = made(make, START_HOME, noted)
    chat.answers.append(text("Mareez ka naam?"))

    await run(conversation, said, CALLER)

    assert outputs(log, "record_phone")  # the second answer's tool was called
    assert last(log, "bot")["text"] == "Mareez ka naam?"  # the first answer was never said
    nudge = chat.requests[-2]["messages"][-1]["content"]
    assert "Check your answer" in nudge and "call record_phone now" in nudge


async def test_a_reply_with_no_tool_stands_when_asked_again_it_calls_none(make):
    chat_only: Turns = [("kya hal hai", [text("Shukriya, bataiye kya madad karoon?"), text("Ji?")])]
    conversation, said, chat, log, _ = made(make, chat_only)

    await run(conversation, said, CALLER)

    assert last(log, "bot")["text"] == "Shukriya, bataiye kya madad karoon?"
    assert "If the caller asks, in any words, for" in chat.requests[-1]["messages"][-1]["content"]
    assert chat.answers == []


async def test_the_open_requests_own_start_tool_is_not_offered_but_add_tests_is(make):
    # 2026-12-11: told "new booking" at the open bookings' question, the 9B model pressed it again
    conversation, said, chat, _, _ = made(make, START_HOME, OWN_NUMBER)

    await run(conversation, said, CALLER)

    tools = offered(chat.requests[-1])
    assert "start_home_sampling" not in tools and "add_tests" in tools
    assert ALWAYS - {"start_home_sampling"} <= tools


async def test_a_test_named_before_the_tests_step_waits_for_it(make):
    early: Turns = [("CBC bhi karwana hai", [tool("add_tests", tests=["CBC"]), text("Number?")])]
    conversation, said, _, log, _ = made(make, START_HOME, early, TO_TESTS)
    await run(conversation, said, CALLER)

    assert "CBC is kept for this booking" in outputs(log, "add_tests")[0]
    assert "Added Blood C/E (Complete, CBC)" in outputs(log, "choose_saved_address")[0]


# -- a new patient: the age and gender in the caller's words


async def test_a_new_patient_is_registered_only_with_the_age_and_gender_the_caller_said(make):
    # 2026-12-11: told "mny phly register krwaya tha ab q nh h", the 4B model registered 0 years, male
    complaint: Turns = [
        (
            "mny phly register krwaya tha ab q nh h",
            [tool("record_new_patient", age=0, gender="male"), text("Naam dobara?")],
        ),
        ("mard", [tool("record_new_patient", age=30, gender="male"), text("Umar?")]),
        # The caller's own years win over the model's (2026-12-14: "6 mahine" was sent as 0.5, then 1)
        ("23 saal", [tool("record_new_patient", age=32, gender="male"), text("Pata?")]),
    ]
    conversation, said, _, log, fakes = made(make, START_HOME, OWN_NUMBER, NOT_ON_NUMBER, complaint)

    await run(conversation, said, CALLER)

    refused = outputs(log, "record_new_patient")
    assert "Nothing is registered: the caller has not said the patient's age" in refused[0]
    assert common.example(shared.NOT_FOUND) in refused[0]
    assert "has not said the patient's age" in refused[1] and common.example(shared.ASK_AGE) in refused[1]
    assert fakes["patients"].added == [(CALLER, NewPatient("Ahmed", 23, "male"))]


async def test_words_that_are_no_name_are_not_taken_as_a_patient(make):
    no_name: Turns = [("me nh btana chahta", [tool("record_patient", name="Me Nh Btana Chahta"), text("?")])]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, no_name)

    await run(conversation, said, CALLER)

    assert outputs(log, "record_patient")[0] == shared.NO_NAME


# -- the open bookings: a new one asked for stays new


async def test_an_open_booking_is_not_chosen_when_the_caller_asks_for_another(make):
    # 2026-12-11: "agr ismy kia tw 2 mrtba add ho jay ga app dsri booking me kro" chose booking 163
    start: Turns = [("ghar pe lipid karwana hai", [tool("start_home_sampling", tests=["lipid"]), text("?")])]
    other: Turns = [
        (
            "agr ismy kia tw 2 mrtba add ho jay ga app dsri booking me kro",
            [
                tool("choose_booking", reference="1042"),
                tool("choose_booking", reference="new"),
                text("Pata?"),
            ],
        )
    ]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT, other)
    await keep_open(fakes)

    await run(conversation, said, CALLER)

    went_on = outputs(log, "choose_booking")[0]  # the second press is stale: the step is over
    assert "asked for a new booking, not booking 1042: a new one goes on" in went_on
    assert "Saved addresses on the booking's number" in went_on
    assert last(log, "bot")["state"]["active"] == "home_sampling"


async def test_a_test_already_in_the_open_booking_is_told_so(make):
    start: Turns = [("ghar pe CBC karwana hai", [tool("start_home_sampling", tests=["CBC"]), text("?")])]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT)
    await keep_open(fakes)

    await run(conversation, said, CALLER)

    asked = outputs(log, "record_patient")[0]
    assert "tell the caller that CBC is already in it, and ask whether they want a new booking" in asked
    assert "CBC اس میں پہلے سے شامل ہے۔ کیا اس کے لیے ایک اور نئی بکنگ کروانی ہے؟" in asked
    assert bookings_wording.already_booked(["x"], "Test Caller", ["CBC"]).endswith("کروانی ہے؟")


async def test_going_back_to_the_new_booking_from_an_open_one_puts_it_back_without_asking_again(make):
    # 2026-12-11: back from booking 163 to a new booking, the 9B model was asked about 163 again
    start: Turns = [("ghar pe lipid karwana hai", [tool("start_home_sampling", tests=["lipid"]), text("?")])]
    into_open: Turns = [("isi mein add kar dein", [tool("choose_booking", reference="1042"), text("Card?")])]
    back: Turns = [
        ("nahi nahi, nayi alag booking chahiye", [tool("start_home_sampling", tests=[]), text("Pata?")])
    ]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT, into_open, back)
    reference = await keep_open(fakes)

    await run(conversation, said, CALLER)

    went_back = outputs(log, "start_home_sampling")[1]
    assert f"Booking {reference} is left as it was" in went_back
    assert "Saved addresses on the booking's number" in went_back and "already has open" not in went_back
    state = last(log, "bot")["state"]
    assert state["active"] == "home_sampling" and "update_booking" not in state["forms"]
    assert state["forms"]["home_sampling"]["tests_said"] == ["lipid"]
    assert fakes["requests"].kept[reference][1].data == booking()  # booking 1042 left as it was


# -- other values the caller never said


async def test_an_option_the_caller_did_not_choose_is_not_added(make):
    # 2026-12-10: told "dengue wala" for the CBC asked about, the model also sent "Total RBC" for the RBC
    two: Turns = [("vitamin aur thyroid", [tool("add_tests", tests=["vitamin", "thyroid"]), text("Kaunsa?")])]
    chose: Turns = [
        ("D wala", [tool("add_tests", tests=["Vitamin D Total", "Thyroid Profile"]), text("Thyroid?")])
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, two, chose)

    await run(conversation, said, CALLER)

    answer = outputs(log, "add_tests")[1]
    assert "Added Vitamin D Total" in answer
    assert "Thyroid Profile is not added: the caller did not choose it for 'thyroid'" in answer
    assert "The caller also named 'thyroid', which is still to be chosen" in answer
    tests = last(log, "bot")["state"]["forms"]["home_sampling"]["tests"]
    assert [test["name"] for test in tests] == ["Vitamin D Total"]


async def test_no_card_needs_a_no_in_the_callers_words(make):
    # 2026-12-10: told "ismy 1 or test add kro" at the card step, both models pressed apply_discount('none')
    add: Turns = [("ismy 1 or test add kro", [tool("apply_discount", card="none"), text("Kaunsa test?")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, add)

    await run(conversation, said, CALLER)

    assert "has not said whether they have a card, so nothing is kept" in outputs(log, "apply_discount")[0]
    assert "card" not in last(log, "bot")["state"]["forms"]["home_sampling"]


async def test_a_change_the_caller_did_not_ask_for_changes_nothing(make):
    # 2026-12-10: "g btay ab agy kya krna h" pressed change_detail('card')
    what_next: Turns = [("g btay ab agy kya krna h", [tool("change_detail", detail="tests"), text("?")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, what_next)

    await run(conversation, said, CALLER)

    assert "did not ask to change the tests, so nothing is changed" in outputs(log, "change_detail")[0]
    assert last(log, "bot")["state"]["forms"]["home_sampling"]["tests"]


async def test_a_transfer_is_only_for_a_caller_who_asks_for_a_person(make):
    # 2026-12-10: "g btay ab agy kya krna h" transferred the call (4B, 2 of 3)
    turns: Turns = [
        ("g btay ab agy kya krna h", [tool("transfer_to_human", reason="next steps"), text("?")]),
        ("kisi insaan se baat karwa dein", [tool("transfer_to_human", reason="a person"), text("Hold.")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, turns)

    await run(conversation, said, CALLER)

    refused, started = outputs(log, "transfer_to_human")
    assert "did not ask for a person, so the call is not transferred" in refused
    assert "The transfer has started" in started
    assert [bot["events"] for bot in every(log, "bot")][-2:] == [[], ["transfer"]]


async def test_a_steps_tool_after_off_script_in_the_same_turn_keeps_nothing(make):
    # 2026-12-10: after off_script 'refuses', the 9B model also pressed record_patient('marezz')
    refusal: Turns = [
        (
            "number nahi batana",
            [
                tool("off_script", kind="refuses", caller_said="number nahi batana"),
                tool("record_phone", phone=CALLER),
                text("Zaroori hai."),
            ],
        )
    ]
    conversation, said, _, log, _ = made(make, START_HOME, refusal)

    await run(conversation, said, CALLER)

    assert outputs(log, "record_phone") == [off_script_wording.NOT_AN_ANSWER]
    assert "phone" not in last(log, "bot")["state"]["forms"]["home_sampling"]


async def test_a_sound_alone_answers_no_step(make):
    noise: Turns = [("hmm", [tool("record_phone", phone=CALLER), text("Ji?")])]
    conversation, said, _, log, _ = made(make, START_HOME, noise)

    await run(conversation, said, CALLER)

    assert outputs(log, "record_phone") == [off_script_wording.NOISE_PRESSED]


async def test_a_saved_address_is_taken_only_when_the_caller_picks_it(make):
    which: Turns = [
        ("jo apky pass save h", [tool("choose_saved_address", address="House 1 DHA"), text("Kaunsa?")]),
        ("DHA wala", [tool("choose_saved_address", address="House 1 DHA"), text("Test?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, PATIENT, which)

    await run(conversation, said, CALLER)

    refused, taken = outputs(log, "choose_saved_address")
    assert "has not said which saved address, so none is taken" in refused
    assert "Ask which test they want" in taken


async def test_a_new_address_must_be_said_since_it_was_asked(make):
    # 2026-12-01: told "kal", the model sent an address from earlier in the call
    said_day: Turns = [("kal", [tool("record_new_address", address="A Mall Gulberg Lahore"), text("Pata?")])]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, PATIENT, said_day)

    await run(conversation, said, CALLER)

    assert "has not said this address since it was asked" in outputs(log, "record_new_address")[0]


async def test_a_test_named_with_no_question_is_booked_not_explained(make):
    # 2026-12-11: "mny total rbc ka" pressed test_info (4B, 2 of 3)
    named: Turns = [
        (
            "mny lipid profile ka",
            [tool("test_info", test="lipid profile"), tool("start_home_sampling", tests=["lipid profile"])],
        )
    ]
    conversation, said, chat, log, _ = made(make, named)
    chat.answers.append(text("Number?"))

    await run(conversation, said, CALLER)

    redirected = outputs(log, "test_info")[0]
    assert "asked nothing about it: they want it done" in redirected
    assert "Call start_home_sampling with ['lipid profile'] now" in redirected
    assert last(log, "bot")["state"]["active"] == "home_sampling"


async def test_dropping_the_change_of_an_open_booking_goes_back_to_the_new_one(make):
    # 2026-12-11: told "nayi alag booking chahiye" in it, the 4B model pressed stop_request (3 of 3)
    start: Turns = [("ghar pe lipid karwana hai", [tool("start_home_sampling", tests=["lipid"]), text("?")])]
    into_open: Turns = [("isi mein add kar dein", [tool("choose_booking", reference="1042"), text("Card?")])]
    drop: Turns = [("nahi, nayi alag booking chahiye", [tool("stop_request", reason="new"), text("Pata?")])]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT, into_open, drop)
    reference = await keep_open(fakes)

    await run(conversation, said, CALLER)

    dropped = outputs(log, "stop_request")[0]
    assert f"Booking {reference} is left as it was" in dropped
    assert "Saved addresses on the booking's number" in dropped
    assert last(log, "bot")["state"]["active"] == "home_sampling"


async def test_a_cancellation_is_started_only_when_the_caller_asks_to_cancel(make):
    # 2026-12-11: told "... dsri booking me kro" at the open bookings' question, the 9B model started
    # cancelling the open booking
    start: Turns = [("ghar pe lipid karwana hai", [tool("start_home_sampling", tests=["lipid"]), text("?")])]
    other: Turns = [
        (
            "agr ismy kia tw 2 mrtba add ho jay ga app dsri booking me kro",
            [tool("start_cancel_booking", reference="1042"), text("?")],
        ),
        ("nahi, booking 1042 cancel kar dein", [tool("start_cancel_booking", reference="1042"), text("?")]),
    ]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT, other)
    await keep_open(fakes)

    await run(conversation, said, CALLER)

    refused, started = outputs(log, "start_cancel_booking")
    assert "did not ask to cancel a booking, so no cancellation is started" in refused
    assert "did not ask to cancel" not in started
    assert last(log, "bot")["state"]["active"] == "cancel_booking"


async def test_a_refusal_taken_for_a_question_is_a_refusal(make):
    # 2026-12-11: "me marezz or test ka name nh btana chahta ho" went to off_script 'question' (4B, 3 of 3)
    refusal: Turns = [
        (
            "me marezz or test ka name nh btana chahta ho",
            [tool("off_script", kind="question", caller_said="..."), text("Zaroori hai.")],
        )
    ]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, refusal)

    await run(conversation, said, CALLER)

    assert common.example(off_script_wording.NEEDED) in outputs(log, "off_script")[0]


async def test_words_with_a_number_or_only_common_words_are_no_patients_name(make):
    # 2026-12-11: "acha ismy 1 or test add kro" became the patient "Ismy 1" (4B, 2 of 3)
    turns: Turns = [
        ("acha ismy 1 or test add kro", [tool("record_patient", name="Ismy 1"), text("Naam?")]),
        ("acha ismy or test add kro", [tool("record_patient", name="ismy or test"), text("Naam?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, turns)

    await run(conversation, said, CALLER)

    assert outputs(log, "record_patient") == [shared.NO_NAME, shared.NO_NAME]


async def test_asked_again_the_llm_is_told_the_requests_other_tools_too(make):
    no_tool: Turns = [("acha ismy 1 or test add kro", [text("Kaunsa test?"), text("Kaunsa test?")])]
    conversation, said, chat, _, _ = made(make, START_HOME, OWN_NUMBER, no_tool)

    await run(conversation, said, CALLER)

    nudge = chat.requests[-1]["messages"][-1]["content"]
    assert "call record_patient now" in nudge and "its own tools: add_tests." in nudge


async def test_a_read_back_is_confirmed_only_by_a_clear_yes_and_a_payment_only_as_said(make):
    turns: Turns = [
        ("kya 900 mein sab shamil hai?", [tool("confirm_booking", caller_said="kya 900"), text("Theek?")]),
        ("g han sub thk h", [tool("confirm_booking", caller_said="g han"), text("Payment?")]),
        ("card pr koi discount ho ga", [tool("choose_payment", method="card"), text("Maloom nahi.")]),
        ("cash", [tool("choose_payment", method="cash"), text("Koi baat?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_READ_BACK, turns)

    await run(conversation, said, CALLER)

    refused, confirmed = outputs(log, "confirm_booking")
    assert "has not clearly said yes, so nothing is confirmed" in refused
    assert "has not clearly said yes" not in confirmed
    not_paid, paid = outputs(log, "choose_payment")
    assert "has not said they pay by card, so nothing is noted" in not_paid
    assert "has not said" not in paid
    assert last(log, "bot")["state"]["forms"]["home_sampling"]["payment"] == "cash"


async def test_the_test_asked_about_sent_again_takes_the_option_the_callers_words_pick(make):
    # 2026-12-11: told "dengue wala" for the CBC asked about, the 4B model sent 'CBC' again
    two: Turns = [("vitamin", [tool("add_tests", tests=["vitamin"]), text("Kaunsa?")])]
    chose: Turns = [("B12 wala", [tool("add_tests", tests=["vitamin"]), text("Card?")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, two, chose)

    await run(conversation, said, CALLER)

    assert "Added Vitamin B12" in outputs(log, "add_tests")[1]


async def test_the_answer_to_which_test_a_question_is_about_gets_the_answer(make):
    asks: Turns = [
        ("vitamin kya hota hai?", [tool("test_info", test="vitamin"), text("Kaunsa vitamin?")]),
        ("B12 wala", [tool("test_info", test="Vitamin B12"), text("...")]),
    ]
    conversation, said, _, log, _ = made(make, asks)

    await run(conversation, said, CALLER)

    which, answer = outputs(log, "test_info")
    assert "could be one of" in which
    assert "Vitamin B12" in answer and "they want it done" not in answer  # answered, not booked


async def test_a_transfer_offered_is_taken_on_a_yes(make):
    offer = "معذرت، یہ کام ہم یہاں نہیں کر سکتے۔ کیا آپ ہمارے نمائندے سے بات کرنا چاہیں گے؟"
    turns: Turns = [
        ("meri report ka masla hai", [text(offer), text(offer)]),
        ("g han", [tool("transfer_to_human", reason="report"), text("Hold.")]),
    ]
    conversation, said, _, log, _ = made(make, turns)

    await run(conversation, said, CALLER)

    assert "The transfer has started" in outputs(log, "transfer_to_human")[0]


async def test_a_day_or_time_is_taken_only_when_said(make):
    # 2026-12-11: told "g btay ab agy kya krna h" at the day question, the 4B model chose today
    turns: Turns = [
        ("g btay ab agy kya krna h", [tool("choose_day", day=TOMORROW), text("Kis din?")]),
        ("kal", [tool("choose_day", day=TOMORROW), text("Kis waqt?")]),
        ("theek hai", [tool("choose_time", time="10:00 AM"), text("Kis waqt?")]),
        ("10 baje", [tool("choose_time", time="10:00 AM"), text("Theek?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, NO_CARD, turns)

    await run(conversation, said, CALLER)

    no_day, day = outputs(log, "choose_day")
    assert "has not said a day, so none is taken" in no_day and "has not said" not in day
    no_time, time = outputs(log, "choose_time")
    assert "has not said a time, so none is taken" in no_time and "has not said" not in time
