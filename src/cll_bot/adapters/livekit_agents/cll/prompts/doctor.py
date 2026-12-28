"""Wording for a doctor appointment: what the job is, the doctor's details, an Urdu example per step."""

from __future__ import annotations

import re

from cll_bot.adapters.livekit_agents.cll.prompts.common import WEEKDAYS, given, rupees

TITLE = WANTED = "a doctor appointment"  # told when kept or half done; "When ... they want ..."
URDU = "ڈاکٹر کی اپوائنٹمنٹ"  # its Urdu, when it is offered back
OFFERED = "booking an appointment with one of the lab's doctors"  # "Callers phone for ..."
SERVICE = (
    "Doctor appointment: the caller visits one of the lab's doctors at a lab branch; the lab's team calls "
    "back to fix the time."
)
FOR_APPOINTMENT = "اپوائنٹمنٹ"  # what the patient's name is asked for
ASK_DOCTOR = "جی ضرور۔ آپ کس ڈاکٹر سے، یا کس شعبے کے ڈاکٹر سے ملنا چاہیں گے؟"
# The Urdu below is warm and fits a man's or a woman's voice (the user, 2026-11-26).
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_ABBREVIATION = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?", re.IGNORECASE)


def ask_branch(branches: list[str]) -> str:
    return (
        f"جی، یہ ڈاکٹر ہماری ان برانچوں میں بیٹھتے ہیں: {'، '.join(branches)}۔ آپ کو کون سی برانچ قریب "
        "پڑے گی؟"
    )


def ask_doctor(doctors: list[tuple[str, str]]) -> str:
    """Which of these doctors, each (name, fee) with the fee when the data has one."""
    listed = "، ".join(f"{name} (فیس {fee} روپے)" if fee else name for name, fee in doctors)
    return f"جی، ہمارے پاس {listed} ہیں۔ آپ کس ڈاکٹر سے ملنا پسند کریں گے؟"


def ask_go_ahead(doctor: str, fee: str) -> str:
    """The doctor's fee and whether to go ahead with the appointment. Not "pass your details on"
    (تفصیل): told "yes, send my details", the model asked for a name, number and address itself instead
    of calling the tool (2026-11-26); the next steps ask what is needed."""
    cost = f"{doctor} کی فیس {fee} روپے ہے۔ " if fee else ""
    return f"جی، {cost}کیا میں {doctor} کے ساتھ آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟"


def on_leave(doctor: str) -> str:
    """The doctor asked for is on leave (2026-12-14: told only in English, the model said it garbled)."""
    return f"معذرت، {doctor} ابھی چھٹی پر ہیں۔"


def none_free(specialty: str) -> str:
    """No doctor of the specialty is free now."""
    return (
        f"معذرت، ابھی ہمارے {specialty} ڈاکٹر دستیاب نہیں ہیں۔ کیا آپ کسی اور شعبے کے ڈاکٹر سے ملنا چاہیں گے؟"
    )


# The appointment's time is fixed by the lab's team, never in the call (2026-12-14: asked "Monday 6 baje",
# the model told the doctor's hours and asked again)
TIME_BY_TEAM = "وقت ہماری ٹیم آپ کو کال کر کے طے کرے گی۔ کیا میں آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟"

NOT_SAVED = (
    "معذرت، ابھی آپ کی درخواست محفوظ نہیں ہو سکی۔ ہماری ٹیم آپ کو جلد کال کر کے اپوائنٹمنٹ طے کر لے گی۔"
)


def passed_on(reference: str, phone: str, address: str) -> str:
    return (
        f"بہت شکریہ، آپ کی درخواست آگے بھیج دی گئی ہے، ریفرنس نمبر {reference} ہے۔ "
        f"ہماری ٹیم آپ کو {phone} پر کال کر کے وقت طے کرے گی۔ برانچ کا پتہ ہے: {address}۔"
    )


def doctor_details(facts: dict[str, object]) -> str:
    """'Consultant Gynaecologist; Appointment Based; fee 2,500 rupees; days پیر to ہفتہ; timing ...';
    what the data does not know is left out. Weekdays, also inside the timing ('Mon-Fri: ...'), are given
    in Urdu only: told "Monday (پیر)", the model said منگل for Monday in 3 of 7 calls (2026-11-26)."""
    days = urdu_weekdays(given(facts.get("days")))
    timing = urdu_weekdays(given(facts.get("timing")))
    parts = [
        given(facts.get("designation")),
        given(facts.get("appointment_type")),
        f"fee {rupees(facts.get('fee'))}" if rupees(facts.get("fee")) else "",
        f"days {days}" if days else "",
        f"timing {timing}" if timing else "",
    ]
    return "; ".join(part for part in parts if part)


def urdu_weekdays(text: str) -> str:
    """'Mon-Fri' -> 'پیر-جمعہ': each English weekday, whole or cut short, in Urdu."""
    return WEEKDAY_ABBREVIATION.sub(_weekday, text)


def _weekday(match: re.Match[str]) -> str:
    index = [name[:3].casefold() for name in WEEKDAY_NAMES].index(match.group(1).casefold())
    return WEEKDAYS[index]
