"""Wording for changing and cancelling a home sampling booking (the user, 2026-12-01): what each request
is, and an Urdu example for each step."""

from __future__ import annotations

UPDATE_TITLE = "a change to a home sampling booking"  # told when the request is kept or left half done
UPDATE_URDU = "بکنگ میں تبدیلی"  # its Urdu, when it is offered back
UPDATE_OFFERED = "changing a home sampling booking (adding or removing tests too)"  # "Callers phone for ..."
UPDATE_WANTED = "to change a home sampling booking they already have, or add a test to it"
UPDATE_SERVICE = (
    "Changing a home sampling booking: tests added or removed, or the patient, address, day or time "
    "changed, at least 2 hours before the visit."
)
CANCEL_TITLE = "a home sampling cancellation"
CANCEL_URDU = "بکنگ کی منسوخی"
CANCEL_OFFERED = "cancelling a home sampling booking"
CANCEL_WANTED = "to cancel a home sampling booking"
CANCEL_SERVICE = "Cancelling a home sampling booking, at least 2 hours before the visit."

ASK_CHANGE = (
    "جی بہتر۔ اس بکنگ میں آپ کیا تبدیلی کروانا چاہیں گے، کوئی ٹیسٹ شامل کرنا یا ہٹانا، یا مریض، پتہ، "
    "دن یا وقت؟"
)


def none_for(patient: str) -> str:
    """The patient has no home sampling booking on the number."""
    return f"معذرت، اس نمبر پر {patient} کی ہوم سیمپلنگ کی کوئی بکنگ نہیں ملی۔"


NEW_FOR_TESTS = "اگر آپ چاہیں تو ان ٹیسٹ کے لیے ہم نئی بکنگ کر دیتے ہیں۔"
# Asked to remove a booking's last test (the user, 2026-12-01: what to do is open; they will test it)
LAST_TEST = (
    "A booking keeps at least one test: tell the caller this test cannot be removed on its own; if they do "
    "not want the booking any more, they can cancel it."
)


def which_booking(lines: list[str]) -> str:
    """Which of the number's bookings the caller means."""
    return f"جی، اس نمبر پر یہ بکنگز ہیں: {'؛ '.join(lines)}۔ آپ کس بکنگ کی بات کر رہے ہیں؟"


def booking_line(reference: str, details: str) -> str:
    return f"ریفرنس {reference}: {details}"


def open_bookings(lines: list[str], patient: str, tests: list[str]) -> str:
    """A new booking's patient already has open bookings on the number (the user, 2026-12-02): all are
    read out, then the tests said are added to one of them or booked anew, or, with none said, one of them
    is changed or a new booking made."""
    one = len(lines) == 1
    these = "یہ بکنگ ہے" if one else "یہ بکنگز ہیں"
    which = "اسی بکنگ" if one else "ان میں سے کسی بکنگ"
    told = f"جی، {patient} کی پہلے سے {these}: {'؛ '.join(lines)}۔"
    if tests:
        return f"{told} کیا {', '.join(tests)} {which} میں شامل کر دوں، یا اس کی نئی بکنگ کروانی ہے؟"
    return f"{told} کیا آپ {which} میں تبدیلی کروانا چاہیں گے، یا نئی بکنگ کروانی ہے؟"


def already_booked(lines: list[str], patient: str, tests: list[str]) -> str:
    """The tests said are already in the patient's open booking (2026-12-11: asked whether to add them to
    it, the caller had to point out they would be added twice)."""
    one = len(lines) == 1
    these = "یہ بکنگ ہے" if one else "یہ بکنگز ہیں"
    told = f"جی، {patient} کی پہلے سے {these}: {'؛ '.join(lines)}۔"
    where = "اس" if one else "ان"
    return f"{told} {', '.join(tests)} {where} میں پہلے سے شامل ہے۔ کیا اس کے لیے ایک اور نئی بکنگ کروانی ہے؟"


def too_late(change: str) -> str:
    """The visit is less than 2 hours away; `change` is the Urdu verb's noun: تبدیلی, منسوخی."""
    return f"معذرت، اس بکنگ کے وقت میں دو گھنٹے سے کم رہ گئے ہیں، اس لیے اب اس کی {change} نہیں ہو سکتی۔"


def cancel_read_back(reference: str, details: str) -> str:
    """The booking read back before it is cancelled, saying it cannot be undone."""
    return (
        f"جی، {booking_line(reference, details)}۔ منسوخی کے بعد یہ بکنگ واپس نہیں ہو سکے گی۔ کیا اسے منسوخ "
        "کر دیا جائے؟"
    )


def updated(reference: str, team_fixes_time: bool) -> str:
    then = (
        "ہماری ٹیم آپ کو کال کر کے وقت طے کرے گی"
        if team_fixes_time
        else "ہمارا عملہ اسی وقت آپ کے گھر آئے گا"
    )
    return f"بہت شکریہ، آپ کی بکنگ ریفرنس {reference} میں تبدیلی ہو گئی ہے۔ {then}۔"


def cancelled(reference: str) -> str:
    return f"جی، آپ کی بکنگ ریفرنس {reference} منسوخ کر دی گئی ہے۔"  # what comes next is the next step's


NOT_CHANGED = "معذرت، ابھی یہ تبدیلی محفوظ نہیں ہو سکی۔ ہماری ٹیم آپ کو جلد کال کر کے اسے مکمل کر لے گی۔"
