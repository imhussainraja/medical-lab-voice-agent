"""CLL's home sampling job (a new booking), on a scripted LLM and fake lab data, in the design's order:
number, patient, address, tests, discount card, day, time, read-back, payment, remark."""

from __future__ import annotations

from datetime import date

import pytest
from agent_calls import Turns, every, last, offered, outputs, run
from cll_calls import (
    CBC,
    CONFIRM,
    DAY_AND_TIME,
    NO_CARD,
    OWN_NUMBER,
    PAID,
    PATIENT,
    SAVED_ADDRESS,
    START_HOME,
    TO_READ_BACK,
    TO_TESTS,
    TOMORROW,
    YES,
    made,
)
from cll_fakes import CALLER, FakeFleet, FleetDown, NoPatients, SameFirstName
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.prompts import common, shared
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.form_agent import ANYTHING_ELSE, DONE
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import NewPatient, PatientAddress, TimeSlot


async def test_a_home_sampling_asks_in_the_designs_order_and_keeps_the_booking(make):
    conversation, said, chat, log, fakes = made(make, START_HOME, TO_READ_BACK, CONFIRM)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    start, phone, patient, address, tests, card, day, time, yes, payment, remark = (
        outputs(log, name)[0]
        for name in (
            "start_home_sampling",
            "record_phone",
            "record_patient",
            "choose_saved_address",
            "add_tests",
            "apply_discount",
            "choose_day",
            "choose_time",
            "confirm_booking",
            "choose_payment",
            "record_remark",
        )
    )
    assert f"Offer the number they are calling from, {CALLER}" in start  # the number comes first
    # The name is asked; the names on the number are not read out or told to the LLM (the user, 2026-12-03)
    assert "Never read out or guess any patient's name" in phone
    assert "Test Caller" not in phone and "Other" not in phone
    assert "House 1 DHA; Flat 2 Gulberg" in patient
    assert common.example(wording.ASK_TEST) in address  # the tests after a saved address: no landmark
    assert "Added Blood C/E (Complete, CBC) (900 rupees)." in tests
    assert "The standard fee for Blood C/E (Complete, CBC) is 900 rupees" in tests  # and the card asked
    assert "The amount to pay is 900 rupees" in card and "Do not read out the days" in card
    assert "10:00 AM or 11:30 AM" in day
    # The read-back: the patient's name (the user, 2026-12-03), tests, amount, address, day and time; not
    # the number
    told = "for Test Caller: Blood C/E (Complete, CBC), total 900 rupees; at House 1 DHA; "
    assert told in time and ", at 10:00 AM" in time
    assert CALLER not in time
    assert common.example(wording.ASK_PAYMENT) in yes  # after the caller's yes
    assert common.example(wording.ASK_REMARK) in payment
    assert "reference number 1042" in remark
    # Each step gives an Urdu example with the call's own values
    assert common.example(shared.ask_phone(CALLER)) in start
    assert common.example(shared.ask_patient(wording.FOR_TEST)) in phone
    assert "has no person's name in it, do not call record_patient" in phone  # "mere liye" (2026-12-03)
    assert common.example(wording.ask_saved_address(["House 1 DHA", "Flat 2 Gulberg"])) in patient
    assert common.example(wording.ask_card(900)) in tests
    assert common.example(wording.payable(900)) in card and common.example(wording.ASK_DAY) in card
    urdu_day = common.urdu_day(TOMORROW)
    assert (
        f"تصدیق کر لیجیے: مریض Test Caller، Blood C/E (Complete, CBC)، کل 900 روپے، پتہ House 1 DHA، "
        f"{urdu_day}، صبح 10 بجے۔" in time
    )
    assert "آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر 1042 ہے۔ ہمارا عملہ اسی وقت" in remark
    job, call_id, data = fakes["requests"].saved[0]
    assert (job, call_id) == ("home_sampling", "c1")
    assert data == {
        "phone": CALLER,
        "patient": "Test Caller",
        "patient_details": "registered",
        "address": {"id": 7, "text": "House 1 DHA"},
        "tests": [
            {"id": '["8"]', "name": "Blood C/E (Complete, CBC)", "rate": "900", "genders": "Male,Female"}
        ],
        "card": {"card": None, "percent": 0},
        "day": TOMORROW,
        "time": {"id": 11, "text": "10:00 AM"},
        "confirmed": "haan",
        "payment": "cash",
        "remark": None,
    }
    assert fakes["patients"].added == []  # "Test Caller" is registered on the number
    # The free times are asked again before the booking is kept (taken meanwhile?)
    assert fakes["home_sampling"].asked == [(7, date.fromisoformat(TOMORROW))] * 2
    assert last(log, "bot")["state"]["active"] is None
    assert {"Test Caller", CALLER, "House 1 DHA"} <= set(last(log, "bot")["private"])  # masked in the log


async def test_the_chat_keeps_every_steps_tool_call_and_result(make):
    conversation, said, chat, _, _ = made(make, START_HOME, TO_READ_BACK, CONFIRM)

    await run(conversation, said, CALLER)

    # LiveKit's update_tools dropped the calls of tools no longer offered: the LLM saw itself asking each
    # question with no tool, and went on that way (2026-12-02)
    messages = chat.requests[-1]["messages"]
    called = [call["function"]["name"] for message in messages for call in message.get("tool_calls") or []]
    assert called == [
        "start_home_sampling",
        "record_phone",
        "record_patient",
        "choose_saved_address",
        "add_tests",
        "apply_discount",
        "choose_day",
        "choose_time",
        "confirm_booking",
        "choose_payment",
        "record_remark",
    ]
    assert sum(message["role"] == "tool" for message in messages) == len(called)


async def test_a_test_already_in_the_booking_asks_which_other_test_and_keeps_the_step(make):
    again: Turns = [
        ("ek aur test add karna hai, CBC", [tool("add_tests", tests=["CBC"]), text("Kaunsa aur test?")]),
        ("lipid", [tool("add_tests", tests=["lipid"]), text("Theek hai?")]),
    ]
    conversation, said, chat, log, _ = made(make, START_HOME, TO_READ_BACK, YES, again)

    await run(conversation, said, CALLER)

    # The caller's wish to add a test is answered, not skipped for the payment question (2026-12-02)
    told = outputs(log, "add_tests")[1]
    assert told.startswith("Blood C/E (Complete, CBC) is already in the booking. Tell the caller, and ask")
    assert common.example(wording.ASK_OTHER_TEST) in told and "Ask how they will pay" not in told
    assert {"choose_payment", "add_tests"} <= offered(chat.requests[-2])  # the step's tools stay
    assert "Added Lipid Profile" in outputs(log, "add_tests")[2]
    # A test the caller did not name is never sent
    tools = {spec["function"]["name"]: spec for spec in chat.requests[-1]["tools"]}
    assert (
        "If they want to add a test but name none, call it with [] (it asks which)"
        in tools["add_tests"]["function"]["description"]
    )


async def test_after_the_booking_a_caller_who_needs_nothing_more_is_ended_with_end_call(make):
    bye: Turns = [("nh shukriya", [tool("end_call", reason="the caller is done"), text("Allah hafiz.")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_READ_BACK, CONFIRM, bye)

    await run(conversation, said, CALLER)

    # The booking's last result names end_call: with no step open, nothing else did (2026-12-02)
    assert outputs(log, "record_remark")[0].endswith(ANYTHING_ELSE) and DONE in ANYTHING_ELSE
    assert "call end_call at once" in DONE
    assert last(log, "bot")["events"] == ["hangup"]


async def test_when_fleet_fails_the_name_and_a_new_address_are_asked_and_the_team_fixes_the_time(make):
    rest: Turns = [
        ("0300-1234567", [tool("record_phone", phone="0300-1234567"), text("Mareez?")]),
        ("Ali Khan", [tool("record_patient", name="Ali Khan"), text("Age?")]),
        ("25 saal, larka", [tool("record_new_patient", age=25, gender="male"), text("Pata?")]),
        (
            "House 5 Model Town",
            [tool("record_new_address", address="House 5 Model Town Lahore"), text("Nishani?")],
        ),
        ("koi nahi", [tool("record_landmark", landmark="none"), text("Test?")]),
        *CBC,
        *NO_CARD,
        ("kal", [tool("choose_day", day=TOMORROW), text("Theek hai?")]),
    ]
    conversation, said, chat, log, fakes = made(make, START_HOME, rest, CONFIRM, fleet=FleetDown())

    await run(conversation, said, CALLER)

    assert chat.answers == []
    assert "registered" not in outputs(log, "record_phone")[0]
    assert "team will call to fix the time" in outputs(log, "choose_day")[0]
    assert common.example(wording.ASK_NEW_ADDRESS) in outputs(log, "record_new_patient")[0]  # no saved one
    assert "، وقت ہماری ٹیم طے کرے گی۔ کیا سب درست ہے؟" in outputs(log, "choose_day")[0]
    assert "ہماری ٹیم آپ کو کال کر کے وقت طے کرے گی۔" in outputs(log, "record_remark")[0]
    _, _, data = fakes["requests"].saved[0]
    assert data["time"] == "team" and data["phone"] == CALLER
    assert data["address"] == {"id": None, "text": "House 5 Model Town Lahore", "landmark": None}
    # Each failure is told to the screens; the saved addresses are asked twice
    assert [(e["what"], e["retrying"]) for e in every(log, "lab_failed")] == [
        ("patients on the number", False),  # the patients and saved addresses, once the number is known
        ("saved addresses", True),
        ("saved addresses", False),
        ("adding the patient", False),  # the booking goes on without it
        ("adding the address", False),  # kept in the booking only
    ]
    assert every(log, "lab_failed")[1]["reason"] == "Fleet GET /services/patientaddress/{phone}: HTTP 525"


class AddressesFailOnce(FakeFleet):
    """Fleet whose saved-address lookup fails the first time only."""

    def __init__(self) -> None:
        super().__init__()
        self.address_tries = 0

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        self.address_tries += 1
        if self.address_tries == 1:
            raise EndpointError("Fleet GET /services/patientaddress/{phone}: HTTP 500")
        return await super().find_addresses(phone)


async def test_a_failed_saved_address_lookup_is_tried_again_and_the_addresses_are_offered(make):
    fleet = AddressesFailOnce()
    conversation, said, _, log, _ = made(make, START_HOME, OWN_NUMBER, PATIENT, fleet=fleet)

    await run(conversation, said, CALLER)

    assert fleet.address_tries == 2
    assert "House 1 DHA; Flat 2 Gulberg" in outputs(log, "record_patient")[0]
    assert [(e["what"], e["retrying"]) for e in every(log, "lab_failed")] == [("saved addresses", True)]


async def test_a_time_that_is_not_free_is_refused_with_the_nearest_free_times(make):
    not_free: Turns = [("1 baje", [tool("choose_time", time="1:00 PM"), text("Saarhe gyarah?")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, NO_CARD, DAY_AND_TIME[:1], not_free)

    await run(conversation, said, CALLER)

    refused = outputs(log, "choose_time")[0]
    assert refused.startswith("1:00 PM is not free.")
    assert "صبح 11:30 بجے and صبح 10 بجے" in refused
    assert "time" not in last(log, "bot")["state"]["forms"]["home_sampling"]


class TakenMeanwhile(FakeFleet):
    """Fleet whose 10:00 AM is taken after it was first offered."""

    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        free = await super().time_slots(address, day)
        return free if len(self.asked) == 1 else [slot for slot in free if slot.id != 11]


async def test_a_time_taken_meanwhile_is_told_with_the_nearest_free_times_before_the_booking_is_kept(make):
    again: Turns = [("saarhe gyarah", [tool("choose_time", time="11:30 AM"), text("Theek hai?")])]
    conversation, said, _, log, fakes = made(
        make, START_HOME, TO_READ_BACK, CONFIRM, again, YES, fleet=TakenMeanwhile()
    )

    await run(conversation, said, CALLER)

    taken = outputs(log, "record_remark")[0]  # checked last, just before the booking is kept
    assert taken.startswith("10:00 AM was taken meanwhile.") and "صبح 11:30 بجے" in taken
    assert "Read the booking back" in outputs(log, "choose_time")[1]  # the caller's yes is asked again
    assert "reference number 1042" in outputs(log, "confirm_booking")[1]  # payment and remark stay
    _, _, data = fakes["requests"].saved[0]
    assert data["time"] == {"id": 12, "text": "11:30 AM"}


class NoFreeTime(FakeFleet):
    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        return []


async def test_with_no_free_time_left_on_the_day_the_team_fixes_the_time(make):
    conversation, said, _, log, _ = made(
        make, START_HOME, TO_TESTS, CBC, NO_CARD, DAY_AND_TIME[:1], fleet=NoFreeTime()
    )

    await run(conversation, said, CALLER)

    # No "another day?" (the user, 2026-12-03: an open day has times; with none left, the team calls)
    told = outputs(log, "choose_day")[0]
    assert "No free times are left on that day, so the team will call to fix the time." in told
    assert "Read the booking back" in told and "end_call" not in told
    assert last(log, "bot")["state"]["forms"]["home_sampling"]["time"] == "team"


async def test_a_test_named_again_is_neither_listed_nor_added_twice(make):
    twice: Turns = [
        ("ghar pe lipid", [tool("start_home_sampling", tests=["lipid"]), text("Number?")]),
        *OWN_NUMBER,
        # the start tool is not offered once the booking is open: add_tests keeps tests named early
        ("lipid wali", [tool("add_tests", tests=["Lipid", "lipid profile"]), text("Mareez?")]),
        *PATIENT,
        *SAVED_ADDRESS,
    ]
    conversation, said, _, log, _ = made(make, twice)

    await run(conversation, said, CALLER)

    reached = outputs(log, "choose_saved_address")[0]
    assert reached.count("Added Lipid Profile") == 1 and "Lipid Profile is already in the booking." in reached
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert [test["name"] for test in form["tests"]] == ["Lipid Profile"]


async def test_any_day_from_today_on_can_be_booked_and_a_past_day_is_refused(make):
    days: Turns = [
        ("pichle hafte", [tool("choose_day", day="2020-01-01"), text("Kis din?")]),
        ("15 january 2099", [tool("choose_day", day="2099-01-15"), text("Waqt?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, NO_CARD, days)

    await run(conversation, said, CALLER)

    # No limit on how far ahead (the user, 2026-12-03: was the next 7 days)
    assert "A later day can be booked too: pass its date." in outputs(log, "apply_discount")[0]
    past, far = outputs(log, "choose_day")
    assert past.startswith("That day has passed") and "2099" not in past
    assert "15 January" in far
    assert last(log, "bot")["state"]["forms"]["home_sampling"]["day"] == "2099-01-15"


async def test_a_test_not_collected_at_home_is_refused_and_the_tests_are_asked_again(make):
    refused: Turns = [("bone marrow", [tool("add_tests", tests=["bone marrow"]), text("Ghar par nahi.")])]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, refused)

    await run(conversation, said, CALLER)

    output = outputs(log, "add_tests")[0]
    assert "Bone Marrow Biopsy is not collected at home" in output and "Ask which test" in output
    assert "tests" not in last(log, "bot")["state"]["forms"]["home_sampling"]


async def test_a_test_for_the_other_gender_is_refused_also_one_named_with_the_start_tool(make):
    at_once: Turns = [
        ("ghar pe pap smear", [tool("start_home_sampling", tests=["pap smear"]), text("Number?")]),
    ]
    pap: Turns = [("pap smear bhi", [tool("add_tests", tests=["pap smear"]), text("Nahi ho sakta.")])]
    conversation, said, _, log, _ = made(make, at_once, TO_TESTS, pap)

    await run(conversation, said, CALLER)

    # Looked up at the tests step, after the number, patient and address (the design's order)
    assert "Pap Smear" not in outputs(log, "start_home_sampling")[0]
    refused = outputs(log, "choose_saved_address")[0]  # "Test Caller" is a man (sex code 1)
    assert "Pap Smear is only for Female patients" in refused and "Ask which test" in refused
    assert "Pap Smear is only for Female patients" in outputs(log, "add_tests")[0]
    assert not last(log, "bot")["state"]["forms"]["home_sampling"].get("tests")


async def test_a_test_for_women_is_booked_for_a_woman(make):
    woman: Turns = [
        *OWN_NUMBER,
        ("Other ke liye", [tool("record_patient", name="Other"), text("Pata?")]),  # sex code 2
        *SAVED_ADDRESS,
        ("pap smear", [tool("add_tests", tests=["pap smear"]), text("Card?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, woman)

    await run(conversation, said, CALLER)

    assert "Added Pap Smear (3,000 rupees)." in outputs(log, "add_tests")[0]


async def test_a_card_not_on_the_list_gives_the_standard_fee_and_a_test_added_later_tells_the_new_amount(
    make,
):
    card: Turns = [
        ("gold card hai", [tool("apply_discount", card="Gold Card"), text("Kis din?")]),
        ("lipid bhi", [tool("add_tests", tests=["lipid"]), text("Kis din?")]),
        ("CBC hata dein", [tool("remove_test", test="Blood C/E (Complete, CBC)"), text("Kis din?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, CBC, card)

    await run(conversation, said, CALLER)

    applied = outputs(log, "apply_discount")[0]
    assert "'Gold Card' is not a discount card of the lab: the standard fee applies" in applied
    assert "First tell the caller this, then the amount to pay (900 rupees)" in applied
    assert "The amount to pay is 3600 rupees" in outputs(log, "add_tests")[1]  # the card stays
    removed = outputs(log, "remove_test")[0]
    assert removed.startswith("Removed Blood C/E (Complete, CBC). The amount to pay is 2700 rupees")
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert [test["name"] for test in form["tests"]] == ["Lipid Profile"]
    assert form["card"] == {"card": None, "percent": 0}


async def test_a_test_added_after_the_yes_reads_the_booking_back_again_with_the_new_total(make):
    late: Turns = [("lipid bhi", [tool("add_tests", tests=["lipid"]), text("Theek hai?")]), *YES]
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, YES, late, PAID)

    await run(conversation, said, CALLER)

    again = outputs(log, "add_tests")[1]
    assert "Read the booking back" in again and "total 3600 rupees" in again  # the design: said again
    _, _, data = fakes["requests"].saved[0]
    assert [test["name"] for test in data["tests"]] == ["Blood C/E (Complete, CBC)", "Lipid Profile"]


async def test_a_remark_is_kept_for_the_team(make):
    paid: Turns = [
        *YES,
        ("card se", [tool("choose_payment", method="card"), text("Koi baat?")]),
        ("masjid ke saath", [tool("record_remark", remark="Masjid ke saath wala ghar"), text("Ho gayi.")]),
    ]
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, paid)

    await run(conversation, said, CALLER)

    _, _, data = fakes["requests"].saved[0]
    assert (data["payment"], data["remark"]) == ("card", "Masjid ke saath wala ghar")
    assert "Masjid ke saath wala ghar" in last(log, "bot")["private"]


class StoreDown:
    """The request store while Postgres fails."""

    async def save(self, workflow: str, call_id: str, data: dict) -> str:
        raise EndpointError("Postgres saving a request: ConnectionRefusedError")

    async def close(self) -> None:
        pass


async def test_a_booking_that_cannot_be_saved_is_kept_for_the_team_who_will_call(make):
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, CONFIRM)
    fakes["requests"].save = StoreDown().save  # the store fails only when the booking is kept

    await run(conversation, said, CALLER)

    done = outputs(log, "record_remark")[0]
    assert "could not be saved now; it is kept for the lab's team" in done
    assert common.example(wording.NOT_SAVED) in done
    failed = last(log, "lab_failed")
    assert failed["what"] == "saving the booking" and failed["kept"]["tests"][0]["name"].startswith("Blood")


async def test_the_caller_can_drop_the_request_and_nothing_is_saved(make):
    stop: Turns = [("rehne dein", [tool("stop_request", reason="rehne dein"), text("Theek hai.")])]
    conversation, said, _, log, fakes = made(make, START_HOME, TO_READ_BACK, stop)

    await run(conversation, said, CALLER)

    dropped = outputs(log, "stop_request")[0]
    assert "is dropped; nothing is saved or cancelled." in dropped and dropped.endswith(ANYTHING_ELSE)
    assert common.DROPPED in dropped  # not "cancelled": no booking was made (2026-12-10)
    assert fakes["requests"].saved == [] and last(log, "bot")["state"]["forms"] == {}


def _patient_named(name: str, *details: tuple[int, str], number: str = CALLER) -> Turns:
    """The caller gives the booking's number, names the patient, and for a new patient gives the age and
    gender."""
    turns: Turns = [(number, [tool("record_phone", phone=number), text("Mareez?")])]
    turns += [(name, [tool("record_patient", name=name), text("Next?")])]
    turns += [  # the age and gender in the caller's words (heard.py): never guessed
        (
            f"{age} saal, {'larki' if gender == 'female' else 'larka'}",
            [tool("record_new_patient", age=age, gender=gender), text("Pata?")],
        )
        for age, gender in details
    ]
    return turns


SAVED_ADDRESSES = "Saved addresses on the booking's number: House 1 DHA"


async def test_a_new_patients_age_and_gender_are_asked_then_the_patient_is_added_on_the_number(make):
    conversation, said, _chat, log, fakes = made(make, START_HOME, _patient_named(" usma ", (25, "female")))

    await run(conversation, said, CALLER)

    asked = outputs(log, "record_patient")[0]
    assert "usma is not registered on the booking's number" in asked
    assert common.example(shared.NOT_ON_NUMBER) in asked
    assert fakes["patients"].added == [(CALLER, NewPatient("usma", 25, "female"))]
    assert SAVED_ADDRESSES in outputs(log, "record_new_patient")[0]  # the booking goes on
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert form["patient_details"] == {"age": 25, "gender": "female"}


async def test_an_age_that_is_not_one_is_asked_again(make):
    conversation, said, _chat, log, fakes = made(make, START_HOME, _patient_named("Usma", (250, "female")))

    await run(conversation, said, CALLER)

    assert outputs(log, "record_new_patient")[0] == shared.NO_AGE and fakes["patients"].added == []


@pytest.mark.parametrize(("name", "kept"), [("test caller", "Test Caller"), ("Other", "Other")])
async def test_a_registered_full_name_goes_on_to_the_address_unasked(make, name: str, kept: str):
    conversation, said, _chat, log, fakes = made(make, START_HOME, _patient_named(name))

    await run(conversation, said, CALLER)

    assert SAVED_ADDRESSES in outputs(log, "record_patient")[0]  # no age asked
    assert fakes["patients"].added == []
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert (form["patient"], form["patient_details"]) == (kept, "registered")


async def test_another_number_gives_its_own_patients_and_addresses_and_a_new_patient_goes_on_it(make):
    other = "03111111111"  # nobody registered and no address saved on it
    conversation, said, _chat, log, fakes = made(
        make, START_HOME, _patient_named("Ahmed", (30, "male"), number=other)
    )

    await run(conversation, said, CALLER)

    assert "registered" not in outputs(log, "record_phone")[0]  # not the caller's own patients
    assert fakes["patients"].added == [(other, NewPatient("Ahmed", 30, "male"))]
    assert common.example(wording.ASK_NEW_ADDRESS) in outputs(log, "record_new_patient")[0]
    assert fakes["patients"].numbers == [other]  # the caller's own number was never looked up


async def test_changing_the_number_asks_the_patient_and_the_address_again(make):
    change: Turns = [
        ("number badalna hai", [tool("change_detail", detail="phone"), text("Naya number?")]),
        ("03111111111", [tool("record_phone", phone="03111111111"), text("Mareez?")]),
    ]
    conversation, said, _chat, log, _fakes = made(make, START_HOME, TO_TESTS, change)

    await run(conversation, said, CALLER)

    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert {"patient", "patient_details", "address"}.isdisjoint(form) and form["phone"] == "03111111111"
    assert "Earlier in this call" not in outputs(log, "change_detail")[0]  # its own number is not offered
    assert "Ask for the patient's full name" in outputs(log, "record_phone")[-1]  # nobody on the new number


def _answered(*turns: tuple[str, str, dict]) -> Turns:
    """The caller's answers to the patient step: (words, tool, the tool's arguments)."""
    return [(words, [tool(name, **args), text("Next?")]) for words, name, args in turns]


@pytest.mark.parametrize("name", ["Test Calr", "test", "Caller"])  # a close spelling, a part of the name
async def test_one_name_matching_not_in_full_is_asked_about_and_a_yes_takes_it(make, name: str):
    turns = _patient_named(name) + _answered(("g", "confirm_patient", {"answer": "yes"}))
    conversation, said, _chat, log, fakes = made(make, START_HOME, turns)

    await run(conversation, said, CALLER)

    asked = outputs(log, "record_patient")[0]
    assert "Test Caller on the booking's number matches the name the caller said, but not in full" in asked
    assert "read out no other name" in asked
    # On the Space a "nahi" pressed record_patient with the old name again (2026-12-03)
    assert "Whatever the caller answers to this, call confirm_patient" in asked
    assert common.example(shared.is_it_for(wording.FOR_TEST, "Test Caller")) in asked
    assert "Other" not in asked
    assert SAVED_ADDRESSES in outputs(log, "confirm_patient")[0] and fakes["patients"].added == []
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert (form["patient"], form["patient_details"]) == ("Test Caller", "registered")
    assert "patient_guess" not in form


async def test_a_no_to_the_close_name_asks_whether_it_is_a_new_patient_before_adding_one(make):
    turns = _patient_named("Test Calr") + _answered(
        ("nahi", "confirm_patient", {"answer": "no"}),
        ("naye hain, 30 saal, larka", "record_new_patient", {"age": 30, "gender": "male"}),
    )
    conversation, said, _chat, log, fakes = made(make, START_HOME, turns)

    await run(conversation, said, CALLER)

    asked = outputs(log, "confirm_patient")[0]
    assert "Test Calr is not registered on the booking's number" in asked
    assert common.example(shared.NOT_ON_NUMBER) in asked
    assert fakes["patients"].added == [(CALLER, NewPatient("Test Calr", 30, "male"))]


async def test_a_name_not_on_the_number_can_be_said_again(make):
    turns = _patient_named("Bilal") + _answered(
        ("nahi, Test Caller", "record_patient", {"name": "Test Caller"})
    )
    conversation, said, _chat, log, fakes = made(make, START_HOME, turns)

    await run(conversation, said, CALLER)

    assert common.example(shared.NOT_ON_NUMBER) in outputs(log, "record_patient")[0]
    assert SAVED_ADDRESSES in outputs(log, "record_patient")[1] and fakes["patients"].added == []
    assert last(log, "bot")["state"]["forms"]["home_sampling"]["patient"] == "Test Caller"


async def test_several_matching_names_are_read_out_and_the_caller_chooses(make):
    turns = _patient_named("Ali") + _answered(("Raza wale", "choose_patient", {"name": "Ali Raza"}))
    conversation, said, chat, log, fakes = made(make, START_HOME, turns, fleet=SameFirstName())

    await run(conversation, said, CALLER)

    # Only the matching names, and the caller chooses (the user, 2026-12-03)
    asked = outputs(log, "record_patient")[0]
    assert "These names on the booking's number match the name the caller said: Ali Raza, Ali Khan." in asked
    assert common.example(shared.which_of(["Ali Raza", "Ali Khan"], wording.FOR_TEST)) in asked
    tools = {spec["function"]["name"]: spec for spec in chat.requests[-2]["tools"]}
    choice = tools["choose_patient"]["function"]["parameters"]["properties"]["name"]
    assert choice["enum"] == ["Ali Raza", "Ali Khan", "none"]
    form = last(log, "bot")["state"]["forms"]["home_sampling"]
    assert (form["patient"], form["patient_details"]) == ("Ali Raza", "registered")
    assert "patient_guess" not in form and fakes["patients"].added == []


async def test_none_of_the_matching_names_asks_whether_it_is_a_new_patient(make):
    turns = _patient_named("Ali") + _answered(("koi nahi", "choose_patient", {"name": "none"}))
    conversation, said, _chat, log, fakes = made(make, START_HOME, turns, fleet=SameFirstName())

    await run(conversation, said, CALLER)

    asked = outputs(log, "choose_patient")[0]
    assert "Ali is not registered on the booking's number" in asked
    assert common.example(shared.NOT_ON_NUMBER) in asked and fakes["patients"].added == []


async def test_with_no_patient_on_the_number_the_name_is_asked(make):
    conversation, said, _chat, log, _fakes = made(make, START_HOME, OWN_NUMBER, fleet=NoPatients())

    await run(conversation, said, CALLER)

    asked = outputs(log, "record_phone")[0]
    assert "registered" not in asked and common.example(shared.ask_patient(wording.FOR_TEST)) in asked


async def test_a_number_that_is_not_a_mobile_is_refused_and_nobody_is_added(make):
    turns = _patient_named("Usma", (25, "female"), number="2000")  # a softphone extension
    conversation, said, _chat, log, fakes = made(make, START_HOME, turns)

    await run(conversation, said, CALLER)

    assert outputs(log, "record_phone")[0] == shared.NOT_MOBILE and fakes["patients"].added == []


async def test_a_new_address_is_saved_on_the_bookings_number_and_the_team_fixes_the_time(make):
    new_address: Turns = [
        # no tool: asked once more (form_agent.py llm_node), and with none again the first reply stands
        ("naye pate par", [text("Pata bata dijiye."), text("Pata?")]),
        (
            "45 B block Model Town Lahore",
            [tool("record_new_address", address=" 45 B block Model Town Lahore "), text("Nishani?")],
        ),
        ("masjid ke saath", [tool("record_landmark", landmark="Jamia masjid ke saath"), text("Test?")]),
        *CBC,
        *NO_CARD,
        ("kal", [tool("choose_day", day=TOMORROW), text("Theek hai?")]),
    ]
    conversation, said, _chat, log, fakes = made(make, START_HOME, OWN_NUMBER, PATIENT, new_address, CONFIRM)

    await run(conversation, said, CALLER)

    # The landmark right after a new address (the user, 2026-12-03), saved with it on the number
    assert common.example(wording.ASK_LANDMARK) in outputs(log, "record_new_address")[0]
    assert common.example(wording.ASK_TEST) in outputs(log, "record_landmark")[0]
    landmark = "Jamia masjid ke saath"
    assert fakes["patients"].added_addresses == [(CALLER, "45 B block Model Town Lahore", landmark)]
    assert "team will call to fix the time" in outputs(log, "choose_day")[0]  # no map position
    _, _, data = fakes["requests"].saved[0]
    assert data["address"] == {"id": 901, "text": "45 B block Model Town Lahore", "landmark": landmark}
    assert data["time"] == "team"


async def test_an_address_changed_is_told_once_and_a_first_answer_is_not(make):
    change: Turns = [
        ("pata badalna hai", [tool("change_detail", detail="address"), text("Naya pata?")]),
        ("House 9 Johar Town", [tool("record_new_address", address="House 9 Johar Town"), text("Nishani?")]),
        ("koi nahi", [tool("record_landmark", landmark="none"), text("Next?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, change)

    await run(conversation, said, CALLER)

    told = outputs(log, "record_new_address")[0]
    assert "First tell the caller the change: the new address House 9 Johar Town is noted." in told
    assert common.example(shared.new_address("House 9 Johar Town")) in told
    assert common.example(wording.ASK_LANDMARK) in told  # then the step goes on
    assert "First tell the caller the change" not in outputs(log, "record_landmark")[0]
    # The first address, number and patient are not told back as changes
    for name in ("record_phone", "record_patient", "choose_saved_address"):
        assert "First tell the caller the change" not in outputs(log, name)[0]


async def test_a_patient_changed_is_told_once_known(make):
    change: Turns = [
        ("mareez badalna hai", [tool("change_detail", detail="patient"), text("Naam?")]),
        ("Other ke liye", [tool("record_patient", name="Other"), text("Next?")]),
    ]
    conversation, said, _, log, _ = made(make, START_HOME, TO_TESTS, change)

    await run(conversation, said, CALLER)

    told = outputs(log, "record_patient")[1]
    assert "First tell the caller the change: the patient is now Other." in told
    assert common.example(shared.changed("مریض", "Other")) in told
