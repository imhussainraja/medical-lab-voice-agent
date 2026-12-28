"""Finding the home sampling booking a caller wants to change or cancel (the user, 2026-12-01).

After the booking's number and the patient (the user, 2026-12-03): the patient's open bookings on the
number in the request store (only the bot's own, which is enough
for now), of which only those whose visit is still 2 hours or more away can be changed or cancelled. With
one, it is taken; with several, the caller chooses (choose_booking); with none, the caller is told why and
the request ends. A new booking finds its patient's open bookings the same way
(home_sampling/open_bookings.py).
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum list of choose_booking is a local variable.

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from typing import Annotated, Any

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard, when
from cll_bot.adapters.livekit_agents.cll.jobs import shared
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.prompts import bookings as wording
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as booking_wording
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import StoredRequest

BOOKED = "home_sampling"  # the job whose bookings are changed and cancelled
NOTICE = timedelta(hours=2)  # a booking changes or is cancelled only this long or more before its visit
NEW = "new"  # choose_booking's answer for a new booking instead of an open one
Load = Callable[[StoredRequest], None]
Take = Callable[[StoredRequest | None], Awaitable[str]]  # None: a new booking


@dataclass(frozen=True)
class Change:
    """What is done to a booking, in the words the LLM is told."""

    verb: str  # "change"
    done: str  # "changed"
    urdu: str  # the Urdu noun: تبدیلی
    none: str = ""  # what else to say when no booking can be changed


UPDATE = Change(
    "change",
    "changed",
    "تبدیلی",
    "If the caller wanted tests added, offer a new home sampling booking for them; if they agree, call "
    f"start_home_sampling with those tests. {common.example(wording.NEW_FOR_TESTS)}",
)
CANCEL = Change("cancel", "cancelled", "منسوخی")


def visit_at(data: dict[str, Any]) -> datetime | None:
    """When the booking's visit is; a time the team fixes counts from the start of its day."""
    try:
        day = date.fromisoformat(str(data.get("day")))
    except ValueError:
        return None
    time = data.get("time")
    at = common.clock(time.get("text", "")) if isinstance(time, dict) else None
    return datetime.combine(day, at or clock_time.min)


def changeable(data: dict[str, Any], now: datetime) -> bool:
    visit = visit_at(data)
    return visit is not None and visit - now >= NOTICE


def too_late_now(job: Job, change: Change) -> str | None:
    """A note when the booking's visit has come less than 2 hours away during the call, so it is no longer
    changed or cancelled when saved (the call-center test cases, 2026-12-14, Q09); None while it may be."""
    if changeable(job.form["booking"]["data"], job.state.clock()):
        return None
    urdu = wording.too_late(change.urdu)
    return (
        f"The visit is now less than 2 hours away, too late to {change.verb} it; nothing is "
        f"{change.done}. Tell the caller. {common.example(urdu)}"
    )


def details(data: dict[str, Any], *, with_patient: bool = False) -> tuple[str, str]:
    """A booking as told to the LLM, and in Urdu: the tests, the address, the day and the time, and
    with `with_patient` the patient's name first (a read-back, the user, 2026-12-03). A time the team
    is to fix is left out (the user, 2026-12-04: it confused callers in the list of bookings)."""
    tests = ", ".join(test.get("name", "") for test in data.get("tests", []))
    address = (data.get("address") or {}).get("text", "")
    day, time = data.get("day", ""), data.get("time")
    when = f", {time['text']}" if isinstance(time, dict) else ""
    at = common.clock(time["text"]) if isinstance(time, dict) else None
    patient = data.get("patient") if with_patient else None
    told = f"{f'for {patient}: ' if patient else ''}{tests}; at {address}; {common.spoken_day(day)}{when}"
    return told, booking_wording.booking_line(tests, None, address, day, at, patient, tell_team=False)


def same_patient(kept: Any, name: str) -> bool:
    """Whether a booking's patient is this one, case and spacing aside."""
    return isinstance(kept, str) and " ".join(kept.split()).casefold() == " ".join(name.split()).casefold()


async def on_number(job: Job) -> tuple[list[StoredRequest], list[StoredRequest]]:
    """The patient's open bookings on the booking's number (the user, 2026-12-03: only the patient asked
    for), and those of them that can still be changed."""
    found = await job.services.bookings_on(BOOKED, shared.booking_number(job))
    patient = job.form.get("patient")
    if patient:
        found = [booking for booking in found if same_patient(booking.data.get("patient"), patient)]
    now = job.state.clock()
    return found, [booking for booking in found if changeable(booking.data, now)]


def listed(bookings: list[StoredRequest]) -> tuple[str, list[str]]:
    """Bookings as told to the LLM, and their Urdu lines for the example."""
    told = " | ".join(f"reference {booking.reference}: {details(booking.data)[0]}" for booking in bookings)
    return told, [wording.booking_line(booking.reference, details(booking.data)[1]) for booking in bookings]


async def pick(job: Job, notes: list[str], load: Load, change: Change) -> Step | None:
    """The step that finds the booking; None once it is taken (`load` has put it in the form). With
    none to change, the request ends."""
    found, ready = await on_number(job)
    asked = job.form.pop("asked_reference", "")
    patient = job.form["patient"]
    if not ready:
        if found:
            why = f"the visit is less than 2 hours away, too late to {change.verb} it"
            urdu = wording.too_late(change.urdu)
        else:
            why = f"{patient} has no home sampling booking on this number"
            urdu = wording.none_for(patient)
        notes.append(f"No booking can be {change.done}: {why}. Tell the caller. {common.example(urdu)}")
        notes += [change.none] if change.none else []
        return job.agent.finish(job.key, notes)
    chosen = next((booking for booking in ready if booking.reference == asked), None)
    # A reference that is none of the patient's bookings is left out unsaid: told "20 tareekh ki booking",
    # the model sent the date as reference '20' even when told never to (2026-12-03)
    if asked and chosen is None and any(booking.reference == asked for booking in found):
        too_soon = "its visit is less than 2 hours away"
        notes.append(f"Booking {asked} cannot be {change.done}: {too_soon}; tell the caller.")
    if chosen is None and len(ready) == 1:
        chosen = ready[0]
    if chosen is not None:
        load(chosen)
        return None
    told, urdu = listed(ready)

    async def take(booking: StoredRequest | None) -> str:
        load(booking)
        return await job.agent.next_step()

    return Step(
        f"These bookings of {patient} on the number can be {change.done}: {told}. Ask which one the caller "
        "means. "
        f"{common.example(wording.which_booking(urdu))}",
        (choose_tool(job, ready, take),),
    )


def choose_tool(job: Job, ready: list[StoredRequest], take: Take, *, new: bool = False) -> FunctionTool:
    """choose_booking: one of the `ready` bookings, or with `new`, a new booking instead (None to `take`)."""
    by_reference = {booking.reference: booking for booking in ready}
    options = [*by_reference, NEW] if new else list(by_reference)
    or_new = f", or '{NEW}' when they want a new booking instead" if new else ""
    # 2026-12-11: told "agr ismy kia tw 2 mrtba add ho jay ga app dsri booking me kro", the 9B model chose
    # the open booking; told "nh ismy na kry ap new booking kry", it pressed start_home_sampling
    which = (
        f"'{NEW}' whenever they want a new, separate or other booking, in any words, also with a reason "
        '(e.g. "nayi booking", "dusri booking me kro", "is mein nahi, alag kar dein", "new booking"); '
        "a booking's reference only when they want the tests added to that booking or it changed (e.g. "
        '"isi mein add kar dein", "usi booking mein").'
        if new
        else ""
    )

    @function_tool(
        description=f"Call with the reference number of the booking the caller means{or_new}. {which}".strip()
    )
    async def choose_booking(
        reference: Annotated[str, enum_of(options, f"The reference number of the booking{or_new}")],
    ) -> str:
        if stale := job.agent.stale("choose_booking"):
            return stale
        said = reference.strip()
        lines = job.agent.heard_since_asked()
        named = heard.names_word(lines, said)
        if new and said.casefold() == NEW:
            return await take(None)
        if new and not named and heard.asks_new(lines, len(ready)):
            # 2026-12-11: told to call it again with 'new', the 9B model only said "a new booking" and
            # called nothing: the caller's words decide
            went_on = await take(None)
            return f"The caller asked for a new booking, not booking {said}: a new one goes on. {went_on}"
        # The booking the caller's words pick wins over the model's (2026-12-14: "kal wali" chose the
        # booking of the day after; a made-up reference was sent 14 times)
        picked = said_booking(lines, ready, job.state.today)
        if picked == heard.BEYOND:
            return (
                f"The caller named a booking past the {len(ready)} read out, so none is taken. Tell them "
                f"kindly there are {len(ready)} and ask which one they mean{or_new}. {job.agent.again()}"
            )
        chosen = picked if isinstance(picked, StoredRequest) else by_reference.get(said)
        if chosen is None:
            return f"Ask which booking they mean: {' or '.join(options)}. {job.agent.again()}"
        return await take(chosen)

    return choose_booking


def said_booking(lines: list[str], bookings: list[StoredRequest], today: date) -> StoredRequest | int | None:
    """The booking the caller's words pick, by its reference, its day ("kal wali"), its place ("dusri
    wali") or its tests or address; heard.BEYOND for a place past the list; None when they pick none."""
    last = lines[-1:]
    said = set(heard.words(last))
    for booking in bookings:
        reference = heard.words([booking.reference])
        if reference and set(reference) <= said and heard.names_word(last, reference[-1]):
            return booking
    day = when.day_said(last, today)
    if day is not None:
        on_day = [booking for booking in bookings if booking.data.get("day") == day.day.isoformat()]
        if len(on_day) == 1:
            return on_day[0]
    place = heard.position(heard.words(last), len(bookings))
    if place is not None:
        return place if place == heard.BEYOND else bookings[place]
    told = [details(booking.data)[0] for booking in bookings]
    picked = heard.picked(last, told)
    return bookings[told.index(picked)] if picked is not None else None


def asked_reference(job: Job, reference: str) -> Callable[[], Any] | None:
    """What the start tool does with a reference the caller said: kept until the bookings are found."""
    if not reference.strip():
        return None

    async def keep() -> str:
        job.form["asked_reference"] = reference.strip()
        return await job.agent.next_step()

    return keep
