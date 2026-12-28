"""Changing and cancelling a home sampling booking (CLL's update and cancel requests), on a scripted LLM
and fake lab data: after the number, the patient (the user, 2026-12-03), then only that patient's open
bookings on the number whose visit is 2 hours or more away."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from agent_calls import Turns, last, outputs, run
from cll_calls import DAY_AND_TIME, NO_CARD, OWN_NUMBER, PATIENT, START_HOME, TOMORROW, YES, made
from cll_fakes import CALLER, SameFirstName
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.jobs import existing
from cll_bot.adapters.livekit_agents.cll.prompts import bookings as wording
from cll_bot.adapters.livekit_agents.cll.prompts import common, shared
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as home_wording
from cll_bot.adapters.livekit_agents.form_agent import ANYTHING_ELSE
from cll_bot.core.models import RequestStatus, StoredRequest

LATER = (date.today() + timedelta(days=2)).isoformat()
CBC_TEST = {"id": '["8"]', "name": "Blood C/E (Complete, CBC)", "rate": "900", "genders": "Male,Female"}
START_UPDATE: Turns = [
    ("booking mein test add karna hai", [tool("start_update_booking", reference=""), text("Number?")])
]
START_CANCEL: Turns = [
    ("booking cancel karni hai", [tool("start_cancel_booking", reference=""), text("Number?")])
]


def booking(day: str = LATER, at: str = "10:00 AM", slot: int = 11) -> dict[str, Any]:
    """A home sampling booking on the caller's number, as the bot keeps one."""
    return {
        "phone": CALLER,
        "patient": "Test Caller",
        "patient_details": "registered",
        "address": {"id": 7, "text": "House 1 DHA"},
        "tests": [CBC_TEST],
        "card": {"card": None, "percent": 0},
        "day": day,
        "time": {"id": slot, "text": at},
        "confirmed": "haan",
        "payment": "cash",
        "remark": None,
    }


def soon(hours: float) -> dict[str, Any]:
    """A booking whose visit is `hours` from now."""
    visit = datetime.now() + timedelta(hours=hours)
    return booking(visit.date().isoformat(), f"{visit:%I:%M %p}".lstrip("0"))


async def keep(fakes: dict[str, Any], *bookings: dict[str, Any]) -> list[str]:
    """Bookings made in earlier calls; their references count from 1042."""
    return [await fakes["requests"].save("home_sampling", "earlier", data) for data in bookings]


def kept(fakes: dict[str, Any], reference: str) -> Any:
    return fakes["requests"].kept[reference][1]


async def test_adding_a_test_asks_the_fee_card_and_payment_again_and_keeps_the_reference(make):
    add: Turns = [
        ("lipid bhi", [tool("add_tests", tests=["lipid"]), text("Card hai?")]),
        *NO_CARD,
        *YES,
        ("cash", [tool("choose_payment", method="cash"), text("Ho gaya.")]),
    ]
    conversation, said, chat, log, fakes = made(make, START_UPDATE, OWN_NUMBER, PATIENT, add)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    assert chat.answers == []
    # Whose booking, asked after the number; no names read out (the user, 2026-12-03)
    assert common.example(shared.ASK_BOOKED_PATIENT) in outputs(log, "record_phone")[0]
    picked = outputs(log, "record_patient")[0]  # the only booking is taken
    assert "The booking, reference 1042: Blood C/E (Complete, CBC); at House 1 DHA; " in picked
    assert "ask what they want to change" in picked and common.example(wording.ASK_CHANGE) in picked
    added = outputs(log, "add_tests")[0]
    assert "Added Lipid Profile (2,700 rupees)" in added
    assert "The standard fee for Blood C/E (Complete, CBC), Lipid Profile is 3600 rupees" in added
    assert "Read the booking back" in outputs(log, "apply_discount")[0]  # the day and time stay
    assert "Ask how they will pay" in outputs(log, "confirm_booking")[0]  # the tests changed
    done = outputs(log, "choose_payment")[0]
    assert "Booking 1042 is changed" in done and common.example(wording.updated("1042", False)) in done
    changed = kept(fakes, "1042")
    assert [test["name"] for test in changed.data["tests"]] == ["Blood C/E (Complete, CBC)", "Lipid Profile"]
    assert changed.status == RequestStatus.OPEN and changed.data["time"] == {"id": 11, "text": "10:00 AM"}
    assert "booking" not in changed.data and "changed" not in changed.data
    assert len(fakes["requests"].kept) == 1  # no new booking
    assert fakes["home_sampling"].asked == []  # its own time is not asked again


async def test_changing_the_day_asks_the_free_times_and_not_the_payment(make):
    change: Turns = [("din badalna hai", [tool("change_detail", detail="day"), text("Kis din?")])]
    conversation, said, _, log, fakes = made(
        make, START_UPDATE, OWN_NUMBER, PATIENT, change, DAY_AND_TIME, YES
    )
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    assert "Ask which day" in outputs(log, "change_detail")[0]
    assert "Booking 1042 is changed" in outputs(log, "confirm_booking")[0]  # no payment asked
    assert kept(fakes, "1042").data["day"] == TOMORROW
    # The free times on the new day, and again before the change is kept
    assert fakes["home_sampling"].asked == [(7, date.fromisoformat(TOMORROW))] * 2


async def test_a_booking_less_than_2_hours_away_cannot_be_changed_and_tests_can_go_into_a_new_one(make):
    new: Turns = [("nayi bana dein", [tool("start_home_sampling", tests=["lipid"]), text("Isi number par?")])]
    conversation, said, _, log, fakes = made(make, START_UPDATE, OWN_NUMBER, PATIENT, new)
    await keep(fakes, soon(hours=1))

    await run(conversation, said, CALLER)

    told = outputs(log, "record_patient")[0]
    assert "No booking can be changed: the visit is less than 2 hours away, too late to change it" in told
    assert common.example(wording.too_late("تبدیلی")) in told
    assert "offer a new home sampling booking for them" in told and told.endswith(ANYTHING_ELSE)
    # The new booking (the design, 2026-12-03): the number and patient kept, not asked about; on from its
    # address
    started = outputs(log, "start_home_sampling")[0]
    assert started.startswith("Saved addresses on the booking's number")  # tests looked up at their step
    assert "Taken from earlier" not in started
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert (form["phone"], form["patient"], form["patient_details"]) == (CALLER, "Test Caller", "registered")
    assert form["tests_said"] == ["lipid"]


async def test_a_new_booking_without_tests_after_a_change_with_no_booking_asks_to_keep_the_details(make):
    new: Turns = [("nayi booking", [tool("start_home_sampling", tests=[]), text("Yehi rakhein?")])]
    conversation, said, _, log, _ = made(make, START_UPDATE, OWN_NUMBER, PATIENT, new)

    await run(conversation, said, CALLER)

    # Only "tests to add" go straight on (the design's arrow); otherwise keep or change, as on a switch
    started = outputs(log, "start_home_sampling")[0]
    assert started.startswith(f"Taken from earlier in this call: phone {CALLER}, patient Test Caller.")


async def test_a_change_offers_only_the_designs_details_to_change(make):
    ask: Turns = [("kya badal sakte hain?", [text("Pata, mareez, din ya waqt.")])]
    conversation, said, chat, _, fakes = made(make, START_UPDATE, OWN_NUMBER, PATIENT, ask)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    tools = {spec["function"]["name"]: spec for spec in chat.requests[-1]["tools"]}
    detail = tools["change_detail"]["function"]["parameters"]["properties"]["detail"]
    # the payment method too (the call-center test cases, 2026-12-14); no card
    assert detail["enum"] == ["phone", "patient", "address", "day", "time", "payment"]
    assert {"add_tests", "remove_test"} <= set(tools)


async def test_with_no_booking_for_the_patient_the_caller_is_told(make):
    conversation, said, _, log, _ = made(make, START_UPDATE, OWN_NUMBER, PATIENT)

    await run(conversation, said, CALLER)

    told = outputs(log, "record_patient")[0]
    assert "Test Caller has no home sampling booking on this number" in told
    assert common.example(wording.none_for("Test Caller")) in told
    assert last(log, "bot")["state"]["forms"] == {}


async def test_the_reference_said_at_the_start_picks_the_booking(make):
    start: Turns = [("1043 badalni hai", [tool("start_update_booking", reference="1043"), text("Number?")])]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT)
    await keep(fakes, booking(), booking(TOMORROW, "11:30 AM", slot=12))

    await run(conversation, said, CALLER)

    assert "The booking, reference 1043: " in outputs(log, "record_patient")[0]


async def test_the_last_test_of_a_booking_cannot_be_removed(make):
    remove: Turns = [
        ("CBC hata dein", [tool("remove_test", test="Blood C/E (Complete, CBC)"), text("Nahi ho sakta.")])
    ]
    conversation, said, _, log, fakes = made(make, START_UPDATE, OWN_NUMBER, PATIENT, remove)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    assert outputs(log, "remove_test")[0] == wording.LAST_TEST  # open: the user will decide
    assert kept(fakes, "1042").data["tests"] == [CBC_TEST]


async def test_cancelling_asks_which_booking_reads_it_back_and_marks_it_cancelled(make):
    cancel: Turns = [
        ("1045 wali", [tool("choose_booking", reference="1045"), text("Pakka?")]),
        ("haan", [tool("confirm_cancel", caller_said="haan"), text("Cancel ho gayi.")]),
    ]
    conversation, said, chat, log, fakes = made(make, START_CANCEL, OWN_NUMBER, PATIENT, cancel)
    other = {**booking(), "patient": "Other"}
    late, first, _, second = await keep(
        fakes, soon(hours=1), booking(), other, booking(TOMORROW, "11:30 AM", slot=12)
    )

    await run(conversation, said, CALLER)

    assert chat.answers == []
    listed = outputs(log, "record_patient")[0]
    assert f"Test Caller on the number can be cancelled: reference {first}: " in listed
    assert f"| reference {second}: " in listed
    assert listed.count("reference ") == 2  # not the one too soon, not the other patient's
    read_back = outputs(log, "choose_booking")[0]
    assert "for Test Caller: Blood C/E" in read_back and "مریض Test Caller، " in read_back
    assert "a cancelled booking cannot be brought back" in read_back
    assert "منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی" in read_back
    assert "Booking 1045 is cancelled" in outputs(log, "confirm_cancel")[0]
    assert [kept(fakes, reference).status for reference in (late, first, second)] == [
        RequestStatus.OPEN,
        RequestStatus.OPEN,
        RequestStatus.CANCELLED,
    ]


async def test_a_new_booking_with_tests_offers_the_patients_open_booking_and_adds_the_tests_to_it(make):
    start: Turns = [
        ("ghar pe lipid karwana hai", [tool("start_home_sampling", tests=["lipid"]), text("Number?")])
    ]
    add: Turns = [
        ("1042 mein add kar dein", [tool("choose_booking", reference="1042"), text("Card hai?")]),
        *NO_CARD,
        *YES,
        ("cash", [tool("choose_payment", method="cash"), text("Ho gaya.")]),
    ]
    conversation, said, chat, log, fakes = made(make, start, OWN_NUMBER, PATIENT, add)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    assert chat.answers == []
    asked = outputs(log, "record_patient")[0]
    assert "Test Caller already has open home sampling bookings on this number: reference 1042: " in asked
    assert "Read them all out and ask whether to add lipid to one of them or make a new booking" in asked
    _, lines = existing.listed([StoredRequest("1042", booking())])  # as it was before the change
    assert common.example(wording.open_bookings(lines, "Test Caller", ["lipid"])) in asked
    assert "کیا lipid اسی بکنگ میں شامل کر دوں، یا اس کی نئی بکنگ کروانی ہے؟" in asked
    added = outputs(log, "choose_booking")[0]  # number and patient kept; no "what to change"
    assert "Added Lipid Profile (2,700 rupees)" in added and "ask what they want to change" not in added
    assert "The standard fee for Blood C/E (Complete, CBC), Lipid Profile is 3600 rupees" in added
    assert "Booking 1042 is changed" in outputs(log, "choose_payment")[0]
    assert [test["name"] for test in kept(fakes, "1042").data["tests"]] == [
        "Blood C/E (Complete, CBC)",
        "Lipid Profile",
    ]
    assert len(fakes["requests"].kept) == 1  # no new booking
    assert "home_sampling" not in last(log, "bot")["state"]["forms"]  # the new booking became the change


async def test_only_the_patients_changeable_bookings_are_read_out_and_a_new_booking_goes_on(make):
    new: Turns = [("nayi booking", [tool("choose_booking", reference="new"), text("Pata?")])]
    conversation, said, chat, log, fakes = made(make, START_HOME, OWN_NUMBER, PATIENT, new)
    other = {**booking(), "patient": "Other"}
    late, first, _, second = await keep(
        fakes, soon(hours=1), booking(), other, booking(TOMORROW, "11:30 AM", slot=12)
    )

    await run(conversation, said, CALLER)

    asked = outputs(log, "record_patient")[0]
    assert f"reference {first}: " in asked and f"| reference {second}: " in asked
    assert asked.count("reference ") == 2  # not the other patient's, not the one too soon
    assert "ask whether they want to change one of them or make a new booking" in asked
    assert "کیا آپ ان میں سے کسی بکنگ میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟" in asked
    tools = {spec["function"]["name"]: spec for spec in chat.requests[-2]["tools"]}
    choice = tools["choose_booking"]["function"]["parameters"]["properties"]["reference"]
    assert choice["enum"] == [first, second, "new"] and late not in choice["enum"]
    assert "Saved addresses on the booking's number" in outputs(log, "choose_booking")[0]
    assert last(log, "bot")["state"]["active"] == "home_sampling"


async def test_choosing_an_open_booking_without_tests_asks_what_to_change(make):
    change: Turns = [
        ("1043 badalni hai", [tool("choose_booking", reference="1043"), text("Kya badalna hai?")])
    ]
    conversation, said, _, log, fakes = made(make, START_HOME, OWN_NUMBER, PATIENT, change)
    await keep(fakes, booking(), booking(TOMORROW, "11:30 AM", slot=12))

    await run(conversation, said, CALLER)

    picked = outputs(log, "choose_booking")[0]
    assert "The booking, reference 1043: " in picked and "ask what they want to change" in picked
    assert last(log, "bot")["state"]["active"] == "update_booking"


async def test_a_change_or_a_cancel_asks_the_number_the_booking_was_made_on(make):
    conversation, said, _, log, _ = made(make, START_CANCEL)

    await run(conversation, said, CALLER)

    # Not the new booking's "یہی نمبر لکھ دوں؟" (the user, 2026-12-02): the number finds the booking
    asked = outputs(log, "start_cancel_booking")[0]
    assert asked.startswith(
        f"Ask on which mobile number the booking was made. Offer the number they are calling from, {CALLER}."
    )
    assert common.example(shared.ask_booked_phone(CALLER)) in asked
    assert "لکھ دوں" not in asked


async def test_a_change_asks_the_booked_number_and_a_new_booking_its_own(make):
    conversation, said, _, log, _ = made(make, START_UPDATE, START_HOME)

    await run(conversation, said, CALLER)

    assert common.example(shared.ask_booked_phone(CALLER)) in outputs(log, "start_update_booking")[0]
    assert common.example(shared.ask_phone(CALLER)) in outputs(log, "start_home_sampling")[0]


async def test_a_booking_less_than_2_hours_away_cannot_be_cancelled(make):
    conversation, said, _, log, fakes = made(make, START_CANCEL, OWN_NUMBER, PATIENT)
    await keep(fakes, soon(hours=1.5))

    await run(conversation, said, CALLER)

    told = outputs(log, "record_patient")[0]
    assert "No booking can be cancelled: the visit is less than 2 hours away, too late to cancel it" in told
    assert "offer a new home sampling" not in told
    assert kept(fakes, "1042").status == RequestStatus.OPEN


async def test_a_name_not_on_the_number_finds_no_booking_and_is_asked_again(make):
    names: Turns = [
        ("Bilal ki", [tool("record_patient", name="Bilal"), text("Naam dobara?")]),
        ("Test Caller ki", [tool("record_patient", name="Test Caller"), text("Pakka?")]),
    ]
    conversation, said, _, log, fakes = made(make, START_CANCEL, OWN_NUMBER, names)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    # No new patient in a change or a cancel (the user, 2026-12-03): the name is asked again
    again, found = outputs(log, "record_patient")
    assert "Bilal is not registered on the booking's number" in again
    assert common.example(shared.NAME_NOT_FOUND) in again and "age" not in again
    assert fakes["patients"].added == []
    assert "Read the booking back, reference 1042: for Test Caller:" in found


async def test_a_cancel_reads_out_the_matching_names_and_none_of_them_asks_the_name_again(make):
    names: Turns = [
        ("Ali ki", [tool("record_patient", name="Ali"), text("Kaunse Ali?")]),
        ("in mein se koi nahi", [tool("choose_patient", name="none"), text("Naam?")]),
    ]
    conversation, said, _, log, fakes = made(make, START_CANCEL, OWN_NUMBER, names, fleet=SameFirstName())

    await run(conversation, said, CALLER)

    asked = outputs(log, "record_patient")[0]
    assert "match the name the caller said: Ali Raza, Ali Khan" in asked
    assert common.example(shared.which_of(["Ali Raza", "Ali Khan"], shared.BOOKED_FOR)) in asked
    # No new patient in a cancel: the name is asked again
    again = outputs(log, "choose_patient")[0]
    assert common.example(shared.NAME_NOT_FOUND) in again and fakes["patients"].added == []


# -- a change told back first (the user, 2026-12-03)

LIPID_TEST = {"id": '["217"]', "name": "Lipid Profile", "rate": "2,700", "genders": "Male,Female"}


async def test_a_test_taken_off_is_told_with_the_tests_the_booking_has_now(make):
    remove: Turns = [
        ("CBC hata dein", [tool("remove_test", test="Blood C/E (Complete, CBC)"), text("Hata diya.")])
    ]
    conversation, said, _, log, fakes = made(make, START_UPDATE, OWN_NUMBER, PATIENT, remove)
    await keep(fakes, {**booking(), "tests": [CBC_TEST, LIPID_TEST]})

    await run(conversation, said, CALLER)

    told = outputs(log, "remove_test")[0]
    change = "Blood C/E (Complete, CBC) taken off; the booking now has Lipid Profile."
    assert f"First tell the caller the change: {change}" in told
    urdu = home_wording.tests_changed(["Blood C/E (Complete, CBC)"], [], ["Lipid Profile"])
    assert common.example(urdu) in told
    assert told.index("First tell the caller the change") < told.index("The standard fee for Lipid Profile")


async def test_a_test_added_to_a_booking_is_told_once(make):
    add: Turns = [
        ("lipid bhi", [tool("add_tests", tests=["lipid"]), text("Card hai?")]),
        *NO_CARD,
    ]
    conversation, said, _, log, fakes = made(make, START_UPDATE, OWN_NUMBER, PATIENT, add)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    added = outputs(log, "add_tests")[0]
    change = "Lipid Profile added; the booking now has Blood C/E (Complete, CBC), Lipid Profile."
    assert f"First tell the caller the change: {change}" in added
    urdu = home_wording.tests_changed([], ["Lipid Profile"], ["Blood C/E (Complete, CBC)", "Lipid Profile"])
    assert common.example(urdu) in added
    assert "First tell the caller the change" not in outputs(log, "apply_discount")[0]  # told once


async def test_a_day_changed_is_told(make):
    turns = (START_UPDATE, OWN_NUMBER, PATIENT)
    change: Turns = [("din badalna hai", [tool("change_detail", detail="day"), text("Kis din?")])]
    conversation, said, _, log, fakes = made(make, *turns, change, DAY_AND_TIME[:1])
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    told = outputs(log, "choose_day")[0]
    assert "First tell the caller the change: the day is now " in told
    assert common.example(shared.changed("دن", common.urdu_day(TOMORROW))) in told


async def test_the_reference_is_never_a_date(make):
    conversation, said, chat, _, _ = made(make, START_UPDATE)

    await run(conversation, said, CALLER)

    # "20 tareekh ki booking" was sent as reference '20' (2026-12-03)
    tools = {spec["function"]["name"]: spec for spec in chat.requests[0]["tools"]}
    for start in ("start_update_booking", "start_cancel_booking"):
        reference = tools[start]["function"]["parameters"]["properties"]["reference"]["description"]
        assert "never use a date, a day, a time, an amount or a phone number" in reference


async def test_a_reference_that_is_no_booking_is_left_out_unsaid(make):
    start: Turns = [
        ("20 tareekh wali booking", [tool("start_update_booking", reference="20"), text("Number?")])
    ]
    conversation, said, _, log, fakes = made(make, start, OWN_NUMBER, PATIENT)
    await keep(fakes, booking())

    await run(conversation, said, CALLER)

    # The model sent the date as the reference (2026-12-03): no "booking 20 cannot be changed"
    picked = outputs(log, "record_patient")[0]
    assert "Booking 20" not in picked and "The booking, reference 1042: " in picked


def test_a_listed_booking_names_its_time_and_leaves_out_one_the_team_is_to_fix():
    team = {**booking(), "time": None}

    told, urdu = existing.details(booking())
    assert told.endswith(", 10:00 AM") and urdu.endswith("صبح 10 بجے")

    told, urdu = existing.details(team)
    assert "team" not in told and "ٹیم" not in urdu
    assert urdu.endswith(common.urdu_day(LATER))
