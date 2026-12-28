"""Wording for home sampling: what the job is, and an Urdu example for each step."""

from __future__ import annotations

from datetime import date, time, timedelta

from cll_bot.adapters.livekit_agents.cll.prompts.common import (
    WEEKDAYS,
    clock,
    spoken_day,
    spoken_time,
    urdu_day,
    urdu_time,
)

TITLE = "a home sampling booking"  # told when the request is kept or left half done
URDU = "گھر پر ٹیسٹ کی بکنگ"  # its Urdu, when it is offered back
OFFERED = "booking a home sampling"  # "Callers phone for ..."
WANTED = "a new home sampling"  # "When the caller wants ..."
SERVICE = (
    "Home sampling: the lab's staff (a rider) goes to the caller's home and takes the sample for the test "
    "there; the caller never takes the sample themselves and never comes anywhere. In Urdu: 'ہمارا عملہ "
    "آپ کے گھر آ کر ٹیسٹ کا نمونہ لے گا'. Never ask when the caller will come: the day and time are when "
    "the lab's staff come, and the tools ask them."
)  # 2026-12-01: with no tool pressed, the model asked "آپ کب آنا چاہتے ہیں؟"; the phrase is not quoted
# here, as the small model says the Urdu it is shown nearly word for word
FOR_TEST = "ٹیسٹ"  # what the patient's name is asked for
# The model asked "which test's sample will be taken?" and "is there any test?" (2026-11-24).
ASK_TEST = "جی ضرور۔ آپ کون سا ٹیسٹ کروانا چاہیں گے؟"
# A test to add, when the caller named none or one already in the booking (2026-12-02: asked with no
# example, the model said "میں وہاں شامل کر دوں گا", a man's form)
ASK_OTHER_TEST = "جی ضرور۔ کون سا ٹیسٹ شامل کرنا ہے؟ اس کا نام بتا دیجیے۔"
# The Urdu below is warm and fits a man's or a woman's voice (the user, 2026-11-26).
ASK_NEW_ADDRESS = "جی، براہِ کرم اپنا پورا پتہ بتا دیجیے، گھر نمبر اور گلی سے لے کر علاقے اور شہر تک۔"
ASK_DAY = "شکریہ۔ ہمارا عملہ کس دن آئے، آپ کے لیے کون سا دن مناسب رہے گا؟"
ASK_PAYMENT = "جی، ادائیگی آپ نقد کریں گے یا کارڈ سے؟"
# A landmark is asked right after a new address; the remark is an open question for anything else, with no
# example of what (the user, 2026-12-03: a remark can be anything, e.g. "bring the card machine")
ASK_LANDMARK = "جی، اس پتے کے قریب کوئی نشانی بتا دیجیے، تاکہ ہمارا عملہ آسانی سے پہنچ سکے۔"
ASK_REMARK = "شکریہ۔ کیا آپ ہماری ٹیم کے لیے کوئی اور بات کہنا چاہیں گے؟"
NOT_SAVED = "معذرت، ابھی بکنگ محفوظ نہیں ہو سکی۔ ہماری ٹیم آپ کو جلد کال کر کے بکنگ مکمل کر لے گی۔"
LISTED_DAYS = 7  # the days named for choose_day; any later day can be booked too (the user, 2026-12-03:
# was a limit of 7 days)
NAMED_TIMES = 2  # this many free times or fewer are named; more are told as first to last


def ask_saved_address(saved: list[str]) -> str:
    """Whether to come to a saved address or another; each saved one is named (the user's chat,
    2026-12-10: unnamed, the caller had to ask "mehfooz pta konsa h")."""
    if len(saved) == 1:
        return f"جی، کیا ہمارا عملہ آپ کے پتے {saved[0]} پر آ جائے، یا کسی اور پتے پر آئے؟"
    named = "، ".join(saved[:-1]) + f" اور {saved[-1]}"
    return f"جی، آپ کے محفوظ پتے یہ ہیں: {named}۔ ہمارا عملہ ان میں سے کس پر آئے، یا کسی اور پتے پر؟"


def ask_card(total: int | None) -> str:
    """The tests' standard fee, and whether the caller has a discount card."""
    fee = f"ان ٹیسٹ کی فیس {total} روپے ہے۔ " if total is not None else ""
    return f"جی، {fee}کیا آپ کے پاس اینونیمس لیب کا کوئی ڈسکاؤنٹ کارڈ ہے؟"


def payable(amount: int) -> str:
    """The amount the caller pays, after a discount card."""
    return f"جی، آپ کی کل رقم {amount} روپے بنتی ہے۔"


def card_unknown(card: str) -> str:
    """A card said that is none of the lab's: the standard fee applies (2026-12-14: told only in English,
    the model never said so)."""
    return f"معذرت، {card} ہماری لیب کا ڈسکاؤنٹ کارڈ نہیں ہے، اس لیے عام فیس لگے گی۔"


# The payment methods the visit takes (2026-12-14: "easypaisa / jazzcash" was noted as card)
ONLY_CASH_OR_CARD = "معذرت، ہمارا عملہ صرف نقد یا کارڈ سے ادائیگی لیتا ہے۔ آپ نقد دیں گے یا کارڈ سے؟"


def past_days(today: date, days: int = LISTED_DAYS) -> dict[str, str]:
    """ISO date -> how to tell it, for the days just past, latest first: 'Wednesday (بدھ), 9 December
    (yesterday)'."""
    return {
        (today - timedelta(days=back)).isoformat(): spoken_day(today - timedelta(days=back))
        + (" (yesterday)" if back == 1 else "")
        for back in range(1, days + 1)
    }


def day_options(today: date, days: int = LISTED_DAYS) -> dict[str, str]:
    """ISO date -> how to tell it: 'Saturday (ہفتہ), 21 November (tomorrow)'."""
    words = {0: " (today)", 1: " (tomorrow)", 2: " (day after tomorrow)"}
    return {
        (today + timedelta(days=ahead)).isoformat(): spoken_day(today + timedelta(days=ahead))
        + words.get(ahead, "")
        for ahead in range(days)
    }


def visit_times(day: date, times: list[time]) -> str:
    """When the lab's staff can come, from the first free time to the last (the user, 2026-11-24), with
    the Urdu sentence to say: the model had told the caller to come to the lab."""
    times = sorted(times)
    if len(times) <= NAMED_TIMES:
        english = " or ".join(spoken_time(at) for at in times)
        urdu = " یا ".join(urdu_time(at) for at in times)
    else:
        english = f"between {spoken_time(times[0])} and {spoken_time(times[-1])}"
        urdu = f"{urdu_time(times[0])} سے {urdu_time(times[-1])} تک"
    return (
        f"The lab's staff can come to the caller's home on {spoken_day(day)}, {english}. Say exactly: "
        f"'جی، ہمارا عملہ {WEEKDAYS[day.weekday()]} کو {urdu} آپ کے گھر آ سکتا ہے۔ آپ کے لیے کون سا وقت "
        "مناسب رہے گا؟'"
    )


def nearest_times(times: list[time], wanted: str, most: int = NAMED_TIMES) -> list[time]:
    """The free times closest to the time the caller asked for ('1:00 AM'); none when it is no time."""
    asked = clock(wanted)
    if asked is None:
        return []
    minutes = asked.hour * 60 + asked.minute
    return sorted(times, key=lambda at: abs(at.hour * 60 + at.minute - minutes))[:most]


def read_back(
    patient: str | None, tests: str, total: int | None, address: str, day: date | str, at: time | None
) -> str:
    """The booking read back in Urdu, with the patient's name (the user, 2026-12-03); `at` is None when
    the team fixes the time."""
    line = booking_line(tests, total, address, day, at, patient)
    return f"جی، ایک بار تصدیق کر لیجیے: {line}۔ کیا سب درست ہے؟"


def booking_line(
    tests: str,
    total: int | None,
    address: str,
    day: date | str,
    at: time | None,
    patient: str | None = None,
    *,
    tell_team: bool = True,
) -> str:
    """'مریض Ali Raza، CBC، کل 900 روپے، پتہ ...، جمعرات 3 دسمبر، صبح 10 بجے' (the patient when given).
    With no time, the team fixes it: said in a read-back, left out with `tell_team=False` (a booking
    named in a list, the user, 2026-12-04)."""
    who = f"مریض {patient}، " if patient else ""
    cost = f"، کل {total} روپے" if total is not None else ""
    when = urdu_time(at) if at else "وقت ہماری ٹیم طے کرے گی" if tell_team else ""
    return f"{who}{tests}{cost}، پتہ {address}، {urdu_day(day)}" + (f"، {when}" if when else "")


def tests_changed(removed: list[str], added: list[str], now: list[str]) -> str:
    """The tests taken off or added, and the tests the booking has now (the user, 2026-12-03)."""
    parts = []
    if removed:
        taken_off = "ہٹا دیا گیا ہے" if len(removed) == 1 else "ہٹا دیے گئے ہیں"
        parts.append(f"{'، '.join(removed)} {taken_off}")
    if added:
        put_in = "شامل کر دیا گیا ہے" if len(added) == 1 else "شامل کر دیے گئے ہیں"
        parts.append(f"{'، '.join(added)} {put_in}")
    listed = now[0] if len(now) == 1 else "، ".join(now[:-1]) + f" اور {now[-1]}"
    has = "ہے" if len(now) == 1 else "ہیں"
    return f"جی، {'، '.join(parts)}۔ اب آپ کی بکنگ میں {listed} {has}۔"


def booked(reference: str, team_fixes_time: bool) -> str:
    """The booking is kept: its reference, and whether the team calls or the staff come at the time."""
    then = (
        "ہماری ٹیم آپ کو کال کر کے وقت طے کرے گی"
        if team_fixes_time
        else "ہمارا عملہ اسی وقت آپ کے گھر آئے گا"
    )
    return f"بہت شکریہ، آپ کی بکنگ ہو گئی ہے، ریفرنس نمبر {reference} ہے۔ {then}۔"
