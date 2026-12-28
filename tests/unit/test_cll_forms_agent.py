"""CLL's forms agent itself, on a scripted LLM and fake lab data: its instructions, switching between
jobs and back (with the number and patient carried over), details taken with the start tool, and
change_detail."""

from __future__ import annotations

from agent_calls import Turns, last, offered, outputs, run
from cll_calls import ALWAYS, CBC, OWN_NUMBER, PATIENT, START_HOME, TO_READ_BACK, TO_TESTS, made
from cll_fakes import CALLER, DHA, JOHAR
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.prompts import bookings as bookings_wording
from cll_bot.adapters.livekit_agents.cll.prompts import common, shared
from cll_bot.adapters.livekit_agents.cll.prompts import doctor as doctor_wording
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as home_wording
from cll_bot.adapters.livekit_agents.cll.prompts import info as info_wording
from cll_bot.adapters.livekit_agents.cll.prompts import off_script as off_script_wording

OFFERED = [
    home_wording.OFFERED,
    bookings_wording.UPDATE_OFFERED,
    bookings_wording.CANCEL_OFFERED,
    doctor_wording.OFFERED,
]
SERVICES = [
    home_wording.SERVICE,
    bookings_wording.UPDATE_SERVICE,
    bookings_wording.CANCEL_SERVICE,
    doctor_wording.SERVICE,
]


async def test_the_first_turn_offers_the_four_requests_and_asks_for_urdu_script_and_short_replies(make):
    conversation, said, chat, _, _ = made(make, [("hello", [text("Ji, farmaiye?")])])

    await run(conversation, said, CALLER)

    first = chat.requests[0]
    assert offered(first) == ALWAYS
    # Every tool takes an argument: with none, the 4B model on the Space wrote endless tabs (2026-11-30)
    assert all(spec["function"]["parameters"]["properties"] for spec in first["tools"])
    assert "1042" not in str(first["tools"])  # the model copied the example reference (2026-12-01)
    instructions = first["messages"][0]["content"]
    assert "Urdu script" in instructions
    # Who the bot is and what callers phone for, then (LiveKit Academy's order) how to speak, the tools,
    # the services and the guardrails
    assert instructions.startswith(common.lab(OFFERED))
    sections = [
        common.TOOL_FIRST,
        "## Output rules",
        common.MANNER,
        common.URDU,
        "## Tools",
        "## Services",
        "\n".join(SERVICES),
        "## Guardrails",
        common.GUARDRAILS,
    ]
    places = [instructions.index(section) for section in sections]
    assert places == sorted(places)
    # The rule the model broke most stands alone at the top and again at the end (2026-12-02)
    assert instructions.endswith(f"{common.TOOL_FIRST} {common.SHORT}")
    assert instructions.count(common.TOOL_FIRST) == 2
    assert "never reply to their answer without its tool" in instructions
    # No easy way out of a step's tool, and the start tools may take what was said before the steps
    assert "If their words are unclear" not in instructions and "never from earlier words" not in instructions
    assert (
        "When the caller wants a new home sampling, call start_home_sampling; when they want to change a "
        "home sampling booking they already have, or add a test to it, call start_update_booking; when they "
        "want to cancel a home sampling booking, call start_cancel_booking; when they want a doctor "
        "appointment, call start_doctor_appointment, as soon as they ask" in instructions
    )
    assert "if the caller no longer wants the request, call stop_request" in instructions
    assert instructions.count(common.SHORT) == 2  # in the rules near the top, and again near the end
    # Spoken on a phone call, also on the chat screen: no formatting a voice would read out
    assert common.SPOKEN in instructions
    assert "chatting in text" not in instructions
    assert "max_completion_tokens" not in first  # a cap made the model press tools again and again


async def test_a_question_about_a_test_is_answered_from_the_lab_list_and_the_booking_goes_on(make):
    asks: Turns = [
        ("CBC kis liye hota hai?", [tool("test_info", test="CBC"), text("Khoon ki kami ke liye.")]),
        *OWN_NUMBER,
    ]
    conversation, said, chat, log, _ = made(make, START_HOME, asks)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    answer = outputs(log, "test_info")[0]
    # The list's "None" and FALSE are told too: told nothing, the model made up its own answer
    assert (
        "Blood C/E (Complete, CBC) is done: To screen for anaemia and infection; no preparation is needed; "
        "no fasting is needed; price: 900 rupees" in answer
    )
    # The booking's current question comes again, with its tool (2026-12-01: told only "go on where it
    # was", the model lost the step)
    assert "adding nothing from your own knowledge" in answer
    # what the list does not tell is not known (2026-12-11: asked when the report comes, it made one up)
    assert f"say plainly you do not have this information, e.g. '{common.NOT_KNOWN_URDU}'" in answer
    assert f"'{common.NOT_KNOWN_URDU}'. Then ask the current question again: Ask for a mobile" in answer
    assert "When the caller answers, call record_phone" in answer
    assert "Ask for the patient's full name" in outputs(log, "record_phone")[0]  # the step was kept
    # Never from the model's own knowledge, in the instructions too
    instructions = chat.requests[0]["messages"][0]["content"]
    assert "never explain a test or a health matter from your own knowledge" in instructions
    assert "A question about a test (what it is for, preparation, fasting) goes to test_info" in instructions


async def test_a_test_question_at_the_card_step_asks_the_card_again(make):
    asks: Turns = [
        ("ye kis liye hai?", [tool("test_info", test="CBC"), text("Khoon ki kami ke liye. Card hai?")]),
        ("nh mere pass koi nh h", [tool("apply_discount", card="none"), text("Kis din?")]),
    ]
    conversation, said, chat, log, _ = made(make, START_HOME, TO_TESTS, CBC, asks)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    answer = outputs(log, "test_info")[0]  # the booking's current question again, with its tool
    assert "Then ask the current question again: The standard fee for Blood C/E (Complete, CBC)" in answer
    assert "call apply_discount" in answer
    assert "The amount to pay is 900 rupees" in outputs(log, "apply_discount")[0]  # the card was taken


async def test_a_step_tool_pressed_again_in_the_same_turn_gets_the_current_question(make):
    # Seen on the Space: record_patient pressed six times in one turn, then an empty reply (2026-11-23)
    twice: Turns = [
        (
            "Test Caller",
            [
                tool("record_patient", name="Test Caller"),
                tool("record_patient", name="Test Caller"),
                text("Pata?"),
            ],
        )
    ]
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, twice)

    await run(conversation, said, CALLER)

    first, again = outputs(log, "record_patient")
    assert again == f"That step is already done. Then ask the current question again: {first}"


async def test_a_question_about_a_test_before_a_booking_offers_to_book_it(make):
    asks: Turns = [
        ("lipid kya hota hai", [tool("test_info", test="lipid"), text("Dil ke liye.")]),
        ("bone marrow biopsy?", [tool("test_info", test="Bone Marrow Biopsy"), text("Team batayegi.")]),
    ]
    conversation, said, chat, log, _ = made(make, asks)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    lipid, biopsy = outputs(log, "test_info")
    assert "preparation: Follow your doctor's advice; fasting is needed; price: 2,700 rupees" in lipid
    assert "adding nothing from your own knowledge" in lipid
    assert lipid.endswith(f"'{common.NOT_KNOWN_URDU}'. Then ask if they want to book it.")
    assert "has no description of Bone Marrow Biopsy" in biopsy and "do not explain it yourself" in biopsy


async def test_a_doctor_mid_booking_takes_over_the_number_and_patient_and_the_booking_goes_on_after(make):
    switch: Turns = [
        (
            "pehle doctor ka appointment",
            [tool("start_doctor_appointment", doctor_or_specialty=""), text("Wahi rakhein?")],
        ),
        ("haan wahi", [tool("keep_details", caller_said="haan wahi"), text("Kaunsa doctor?")]),
        ("Kamran Butt", [tool("choose_doctor_by_name", name="Kamran Butt"), text("Aage barhun?")]),
        ("haan", [tool("confirm_doctor", caller_said="haan"), text("Ho gaya. Test wali booking?")]),
        ("haan", [tool("start_home_sampling", tests=[]), text("Pata?")]),
    ]
    conversation, said, chat, log, _ = made(make, START_HOME, OWN_NUMBER, PATIENT, switch)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    assert "kept for later" in outputs(log, "start_doctor_appointment")[0]
    assert (
        f"Dr. Kamran Butt at {JOHAR}" in outputs(log, "choose_doctor_by_name")[0]
    )  # specialty and branch from data
    # The number and the patient given for the home sampling are carried over, and the caller is asked
    # whether to keep them or change them (the design, 2026-12-01)
    # as a step of its own, before the request's own questions (2026-12-14: asked with the next question,
    # the model skipped it)
    started = outputs(log, "start_doctor_appointment")[0]
    assert (
        f"Taken from earlier in this call: phone {CALLER}, patient Test Caller. Ask only whether to keep "
        "them or change them; nothing else now." in started
    )
    assert common.example(shared.keep_or_change(CALLER, "Test Caller")) in started
    assert "Ask which doctor they want to see" in outputs(log, "keep_details")[0]
    done = outputs(log, "confirm_doctor")[0]  # nothing more to ask
    assert "reference number 1042" in done and "half done (phone: 03001234567, patient: Test Caller)" in done
    assert "Saved addresses on the booking's number" in outputs(log, "start_home_sampling")[-1]  # resumed
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert (form["phone"], form["patient"]) == (CALLER, "Test Caller")


async def test_details_given_when_asking_for_a_job_are_taken_at_once(make):
    at_once: Turns = [
        ("ghar pe CBC karwana hai", [tool("start_home_sampling", tests=["CBC"]), text("Number?")]),
        (
            "pehle gynae doctor",
            [tool("start_doctor_appointment", doctor_or_specialty="Gynaecology"), text("?")],
        ),
    ]
    conversation, said, chat, log, _ = made(make, at_once)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    home = outputs(log, "start_home_sampling")[0]  # the tests wait for their step (the design's order)
    assert "Added" not in home and "When the caller answers, call record_phone;" in home
    # every step names the info tool and the one for words that answer nothing
    assert f"; {info_wording.ASKED}; {off_script_wording.ASKED}." in home
    # asked in the turn the request started: the caller's words may answer it already
    assert home.endswith(common.said_already(["ghar pe CBC karwana hai"], "record_phone"))
    doctor = outputs(log, "start_doctor_appointment")[0]
    assert "kept for later" in doctor and f"{DHA}, {JOHAR}" in doctor  # straight to the branch
    assert last(log, "bot")["state"]["forms"]["doctor_appointment"] == {"specialty": "Gynaecology"}
    assert last(log, "bot")["state"]["forms"]["home_sampling"] == {"tests_said": ["CBC"]}


async def test_changing_the_day_at_the_read_back_asks_the_day_and_the_time_again(make):
    change: Turns = [("din badalna hai", [tool("change_detail", detail="day"), text("Kis din?")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_READ_BACK, change)

    await run(conversation, said, CALLER)

    assert "Ask which day" in outputs(log, "change_detail")[0]
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert "day" not in form and "time" not in form and form["address"]["text"] == "House 1 DHA"
