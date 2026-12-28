"""CLL's wording helpers: free times, Urdu clock times and the free times nearest to one asked for."""

from __future__ import annotations

import re
from datetime import date, time

from cll_bot.adapters.livekit_agents.cll.agent import instructions
from cll_bot.adapters.livekit_agents.cll.conversation import JOBS
from cll_bot.adapters.livekit_agents.cll.prompts import bookings, common, doctor, off_script, shared
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording


def at(*clock: str) -> list[time]:
    return [time.fromisoformat(text) for text in clock]


# Fleet's free times for 2026-11-26 (seen 2026-11-24): 12:30, 2, 4 and 6 AM, then every half hour
# until 11:30 PM
FLEET_TIMES = (
    at("00:30", "02:00", "04:00", "06:00")
    + [time(hour, minute) for hour in range(6, 24) for minute in (0, 30)][1:]
)


def test_free_times_are_told_from_the_first_to_the_last_with_the_urdu_to_say():
    told = wording.visit_times(date(2026, 11, 26), FLEET_TIMES)

    assert (
        "come to the caller's home on Thursday (جمعرات), 26 November, between 12:30 AM and 11:30 PM" in told
    )
    assert "'جی، ہمارا عملہ جمعرات کو رات 12:30 بجے سے رات 11:30 بجے تک آپ کے گھر آ سکتا ہے۔" in told
    two = wording.visit_times(date(2026, 11, 26), at("11:30", "10:00"))  # too few for first to last
    assert "10:00 AM or 11:30 AM" in two and "صبح 10 بجے یا صبح 11:30 بجے" in two


def test_urdu_times_say_the_part_of_the_day():
    said = [common.urdu_time(at) for at in at("00:30", "06:00", "12:00", "14:00", "17:30", "23:30")]

    assert said == [
        "رات 12:30 بجے",
        "صبح 6 بجے",
        "دوپہر 12 بجے",
        "دوپہر 2 بجے",
        "شام 5:30 بجے",
        "رات 11:30 بجے",
    ]


def all_wording() -> list[str]:
    """Every Urdu text the agent is given: the instructions, the fixed sentences and each step's example."""
    day = date(2026, 11, 26)
    return [
        instructions(JOBS),
        common.WELCOME,
        common.END_INSTRUCTIONS,
        wording.ASK_TEST,
        wording.ASK_NEW_ADDRESS,
        wording.ASK_DAY,
        wording.ask_saved_address(["House 1 DHA"]),
        wording.ask_saved_address(["House 1 DHA", "Flat 2 Gulberg"]),
        wording.visit_times(day, FLEET_TIMES),
        wording.read_back("Test Caller", "Lipid Profile", 2700, "House 1 DHA", day, None),
        wording.ASK_LANDMARK,
        wording.tests_changed(["CBC"], [], ["Lipid Profile"]),
        wording.tests_changed(["CBC", "RBC"], ["Lipid Profile", "HbA1c"], ["Lipid Profile", "HbA1c"]),
        shared.changed("دن", "ہفتہ 5 دسمبر"),
        shared.new_address("House 9 Johar Town"),
        off_script.unclear(1, ""),
        off_script.unclear(2, ""),
        off_script.ENDING,
        off_script.refused(""),
        off_script.confused(""),
        off_script.REFUSED_AGAIN,
        wording.booked("1", team_fixes_time=True),
        wording.booked("1", team_fixes_time=False),
        wording.ask_card(2700),
        wording.ask_card(None),
        wording.payable(2700),
        wording.ASK_PAYMENT,
        wording.ASK_OTHER_TEST,
        wording.ASK_REMARK,
        wording.NOT_SAVED,
        bookings.ASK_CHANGE,
        bookings.none_for("Test Caller"),
        bookings.NEW_FOR_TESTS,
        bookings.which_booking([bookings.booking_line("1", "CBC")]),
        bookings.open_bookings([bookings.booking_line("1", "CBC")], "Test Caller", []),
        bookings.open_bookings([bookings.booking_line("1", "CBC")] * 2, "Test Caller", ["Lipid Profile"]),
        bookings.too_late("تبدیلی"),
        bookings.cancel_read_back("1", "CBC"),
        bookings.updated("1", team_fixes_time=True),
        bookings.updated("1", team_fixes_time=False),
        bookings.cancelled("1"),
        bookings.NOT_CHANGED,
        shared.ask_patient(wording.FOR_TEST),
        shared.ask_patient(doctor.FOR_APPOINTMENT),
        shared.is_it_for(wording.FOR_TEST, "Test Caller"),
        shared.which_of(["Usama", "Usama Kareem"], wording.FOR_TEST),
        shared.ASK_NAME,
        shared.ASK_BOOKED_PATIENT,
        shared.NAME_NOT_FOUND,
        shared.NOT_ON_NUMBER,
        shared.ask_phone("03001234567"),
        shared.ask_phone(None),
        shared.ask_booked_phone("03001234567"),
        shared.ask_booked_phone(None),
        shared.keep_or_change("03001234567"),
        shared.keep_or_change("03001234567", "Test Caller", "House 1 DHA"),
        doctor.ASK_DOCTOR,
        doctor.ask_branch(["Johar Town, Lahore"]),
        doctor.ask_doctor([("Dr. Sara Nawaz", "2,500")]),
        doctor.ask_go_ahead("Dr. Sara Nawaz", "2,500"),
        doctor.passed_on("1", "03001234567", "30-MB DHA"),
        doctor.NOT_SAVED,
    ]


# The bot's own verbs that show a gender: کرتا/کرتی ہوں, رہا/رہی ہوں, کروں گا/گی ...
GENDERED = re.compile(r"(?:تا|تی|رہا|رہی|گیا|گئی) ہوں|وں (?:گا|گی)(?!\w)")


def test_the_wording_fits_a_mans_and_a_womans_voice():
    # the user, 2026-11-26: the voice may be a man's or a woman's
    assert [GENDERED.findall(text) for text in all_wording()] == [[] for _ in all_wording()]
    assert common.NEUTRAL in instructions(JOBS)
    assert GENDERED.search("میں کروں گی") and GENDERED.search("میں کرتا ہوں")  # the check itself works


def test_the_steps_sound_warm():
    # the user, 2026-11-26: replies sounded like a form ("آپ کا نام کیا ہے؟")
    assert shared.ask_patient(wording.FOR_TEST).startswith("جی بہتر۔")
    assert "بتا دیجیے" in wording.ASK_NEW_ADDRESS
    assert "warm" in common.lab([]) and "acknowledgement" in common.MANNER


def test_clock_times_are_said_with_the_part_of_the_day():
    # the user, 2026-11-26: taught through the prompt; its examples agree with urdu_time
    assert common.TIMES in instructions(JOBS)
    for hour in (10, 14, 17, 20):  # one example per part of the day
        assert f"'{common.urdu_time(time(hour))}'" in common.TIMES


def test_a_doctors_weekdays_are_told_in_urdu_only():
    # told "Monday (پیر)", the model said منگل (2026-11-26)
    told = doctor.doctor_details({"days": "Mon to Sat", "timing": "Mon–Fri: 07:00 PM\nSat: 04:00 PM"})

    assert told == "days پیر to ہفتہ; timing پیر–جمعہ: 07:00 PM\nہفتہ: 04:00 PM"


def test_the_nearest_free_times_to_one_not_free():
    assert wording.nearest_times(FLEET_TIMES, "1:00 AM") == at("00:30", "02:00")
    assert wording.nearest_times(FLEET_TIMES, "3 pm") == at("15:00", "14:30")
    assert wording.nearest_times(FLEET_TIMES, "anytime") == []
