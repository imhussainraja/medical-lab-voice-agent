"""Steps every job shares, in this order (the user, 2026-11-27): the booking's mobile number (the caller's
own number is offered), then the patient on that number. A job's saved addresses are that number's too.

The patient (the user, 2026-12-03): the name is asked and the registered names are never read out. The
name said is matched with the patients on the number (`match_name`): the full name, with no other name
matching, is that patient; one name matching otherwise (a part, a close spelling) is asked about ("your
number has ...; is it for them?", confirm_patient); several matching names are read out, only those,
and the caller chooses (choose_patient); none, or a no, asks whether it is a new patient (then the age
and gender, and the patient is registered on the number) or the name again. A change or a cancel asks
the patient to find their booking (the user, 2026-12-03): no new patient there, a name not on the number
is asked again.

On a switch, the number, patient and address already given in the call are carried over into the new
request (`carried_over`), and the caller is asked whether to keep them or change them (the design,
docs/flows/home_sampling.design.mmd).
"""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from collections.abc import Mapping
from typing import Annotated

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.prompts import common, shared
from cll_bot.adapters.livekit_agents.cll.services.caller import Gender, full_name, is_full_name, match_name
from cll_bot.adapters.livekit_agents.form_agent import Form, Step
from cll_bot.core.models import NewPatient
from cll_bot.core.phone import is_mobile, to_local_number

# While the patient is asked: the registered names matching the name said, not in full or more than one
# (asked about). Cleared once the patient is known.
GUESS = "patient_guess"
# The answers of the patient step: the name, then "registered" or a new patient's age and gender. Both
# belong to the booking's number, so a new number asks the patient again.
PATIENT_DEPENDS: Mapping[str, tuple[str, ...]] = {
    "phone": ("patient", "patient_details", GUESS),
    "patient": ("patient_details", GUESS),
}
REGISTERED = "registered"
ANSWERS = ["yes", "no"]
NONE_OF_THEM = "none"  # choose_patient's answer when the patient is none of the names read out
GENDERS = ["male", "female"]
OLDEST = 120
CARRIED = ("phone", "patient", "patient_details", "address")  # carried over into the call's next request


def patient_done(form: Form) -> bool:
    return "patient_details" in form


def booking_number(job: Job) -> str | None:
    """The mobile number the caller gave for the booking (asked before the patient)."""
    return job.form.get("phone")


def carried_over(job: Job) -> Form:
    """The answers a new request takes from earlier in the call: the number, and the patient and the
    address only when they were given on that number."""
    given = job.state.given
    if "phone" not in job.carries or "phone" not in given:
        return {}
    number = given["phone"][1]
    taken: Form = {"phone": number}
    for answer in job.carries:
        if answer in given and answer != "phone" and given[answer][0] == number:
            taken[answer] = given[answer][1]
    if ("patient" in taken) != ("patient_details" in taken):  # a patient comes with their details
        taken.pop("patient", None)
        taken.pop("patient_details", None)
    return taken


async def names_on_number(job: Job) -> dict[str, Gender | None]:
    """The names registered on the booking's number with their genders, asked once a call per number."""
    number = booking_number(job)
    return await job.agent.cached(f"patients:{number}", lambda: job.services.patients_on(number))


async def patient_gender(job: Job) -> Gender | None:
    """The patient's gender: a new patient's as the caller said, a registered one's from the lab system."""
    details = job.form.get("patient_details")
    if isinstance(details, dict):
        return details.get("gender")
    return (await names_on_number(job)).get(job.form.get("patient", "")) if details else None


async def patient_step(job: Job) -> Step:
    """The patient's name, asked without reading out the names on the number; then a close name asked
    about, or for a name not on the number, a new patient's age and gender or the name again."""
    form = job.form
    booking, urdu = job.booking
    finding = job.finds_booking and "booking" not in form  # whose booking to change or cancel
    if finding:
        booking, urdu = "booking", shared.BOOKED_FOR
    if guesses := form.get(GUESS):
        if len(guesses) == 1:
            guess = guesses[0]
            return Step(
                f"{guess} on the booking's number matches the name the caller said, but not in full. Ask "
                f"only whether the {booking} is for {guess}; read out no other name. "
                f"{common.example(shared.is_it_for(urdu, guess))} Whatever the caller answers to this, "
                "call confirm_patient: 'yes' if they agree, 'no' if they do not, in any words or spelling.",
                (_confirm_patient_tool(job),),  # the design's box: record_patient here was pressed for a no
            )
        return Step(
            f"These names on the booking's number match the name the caller said: {', '.join(guesses)}. "
            f"Read out only these and ask which one the {booking} is for. "
            f"{common.example(shared.which_of(guesses, urdu))} Whatever the caller answers to this, call "
            "choose_patient: with the name they chose, or 'none' when it is none of them.",
            (_choose_patient_tool(job, guesses),),
        )
    if "patient" in form and finding:
        return Step(
            f"{form['patient']} is not registered on the booking's number, so there is no booking for them "
            "here. Tell the caller and ask for the patient's name again; no new patient is registered here. "
            f"{common.example(shared.NAME_NOT_FOUND)}",
            (_patient_tool(job),),
        )
    if "patient" in form:
        return Step(
            f"{form['patient']} is not registered on the booking's number. Ask whether this is a new "
            "patient: then ask the patient's age and whether male or female; otherwise the caller says the "
            f"name again. {common.example(shared.NOT_ON_NUMBER)} For the age and gender call "
            "record_new_patient; for a name said again, record_patient; for another mobile number, "
            "change_detail with 'phone'. If they say the patient was registered before, that is no age or "
            "gender: call no tool, and tell them kindly the name is not on this number and ask for it as "
            f"registered, or the new patient's age and gender. {common.example(shared.NOT_FOUND)}",
            (_new_patient_tool(job), _patient_tool(job)),
        )
    names = await names_on_number(job)
    job.state.told.extend(name for name in names if name not in job.state.told)
    ask = common.example(shared.ASK_BOOKED_PATIENT if finding else shared.ask_patient(urdu))
    return Step(
        f"Ask for the patient's full name: the person the {booking} is for, not the {booking}. Never read "
        f"out or guess any patient's name. {ask} If the caller's answer has no person's name in it, do not "
        f"call record_patient: ask for the name. {common.example(shared.ASK_NAME)}",
        (_patient_tool(job),),
    )


def _patient_tool(job: Job) -> FunctionTool:
    @function_tool()
    async def record_patient(name: str) -> str:
        """Call with the full name of the person the test or appointment is for (the patient), as the
        caller said it.

        Call it only with a person's name the caller said, e.g. "Ali Raza". Never fill it with anything
        else (a test's or a doctor's name such as "lipid profile" or "CBC", a phone number, an address,
        or words with no name in them): then do not call it, ask for the patient's name. If they will
        not say it (e.g. "naam nahi batana"), call off_script instead.

        Args:
            name (str): The patient's full name, a person's name such as "Ali Raza"
        """
        if stale := job.agent.stale("record_patient"):
            return stale
        if not shared.is_name(name):
            return shared.NO_NAME
        # The name as the caller spelt it: a close spelling is asked about, never taken as the full name
        form, said = job.form, heard.as_said(" ".join(name.split()), job.agent.heard_since_asked())
        matching = match_name(said, await names_on_number(job))
        if not matching and shared.no_name_words(said):  # "Caller", "marezz", "Me Nh Btana Chahta"
            return shared.NO_NAME
        for answer in ("patient", GUESS):
            form.pop(answer, None)
        if len(matching) == 1 and is_full_name(said, matching[0]):  # the full name, no other matching
            _take(job, matching[0])
        else:  # none: a new patient or the name again; otherwise asked about (the user, 2026-12-03)
            job.agent.remember("patient", said, private=said)
            if matching:
                form[GUESS] = matching
                job.state.told.extend(matching)
        return await job.agent.next_step()

    return record_patient


def _confirm_patient_tool(job: Job) -> FunctionTool:
    @function_tool()
    async def confirm_patient(answer: Annotated[str, enum_of(ANSWERS, "Whether it is that patient")]) -> str:
        """Call with the caller's answer to whether the booking is for the registered name just asked
        about, in any words or spelling: 'yes' when they agree, 'no' when they do not (also when they
        say it is someone else or a new patient). A sound alone (e.g. "hmm") is neither: call
        off_script."""
        if stale := job.agent.stale("confirm_patient"):
            return stale
        if answer not in ANSWERS:
            return f"Ask whether it is for {job.form[GUESS][0]}."
        [guess] = job.form.pop(GUESS)
        if answer == "yes":
            _take(job, guess)
        return await job.agent.next_step()  # no: a new patient, or the name again

    return confirm_patient


def _choose_patient_tool(job: Job, names: list[str]) -> FunctionTool:
    @function_tool()
    async def choose_patient(
        name: Annotated[str, enum_of([*names, NONE_OF_THEM], "The name the caller chose, or 'none'")],
    ) -> str:
        """Call with the name the caller chose from the matching names just read out, in any words or
        spelling, or with 'none' when it is none of them (someone else, or a new patient)."""
        if stale := job.agent.stale("choose_patient"):
            return stale
        if name not in (*names, NONE_OF_THEM):
            return f"Ask which one it is: {', '.join(names)}, or none of them."
        job.form.pop(GUESS)
        if name != NONE_OF_THEM:
            _take(job, name)
        return await job.agent.next_step()  # none: a new patient, or the name again

    return choose_patient


def _take(job: Job, name: str) -> None:
    """The patient is this registered one."""
    job.agent.remember("patient", name, private=name)
    job.agent.remember("patient_details", REGISTERED)


def _new_patient_tool(job: Job) -> FunctionTool:
    @function_tool()
    async def record_new_patient(
        age: float,
        gender: Annotated[str, enum_of(GENDERS, "The patient's gender")],
    ) -> str:
        """Call with the new patient's age and gender, as the caller said them, e.g. "pachees saal,
        larka" is age 25, male; "aurat" or "larki" is female. Only with an age and a gender the caller
        said: a question or a complaint (e.g. "pehle register karwaya tha, ab kyun nahi?") is neither,
        so then do not call it.

        Args:
            age (float): The patient's age in years, as the caller said it; 0 for a baby under a year
        """
        if stale := job.agent.stale("record_new_patient"):
            return stale
        lines = job.agent.heard_since_asked()
        said_age = heard.age_said(lines)  # the caller's own years, over the model's ("6 mahine": 0)
        age = said_age if said_age is not None else int(age)
        if not 0 <= age <= OLDEST:
            return shared.NO_AGE
        if gender not in GENDERS:
            return shared.NO_GENDER
        # 2026-12-11: told "mny phly register krwaya tha ab q nh h", the 4B model registered the patient as
        # 0 years, male: the age and gender must be in the caller's words
        no_age, no_gender = heard.age_missing(lines, age), heard.gender_missing(lines, gender)
        if no_age or no_gender:
            return shared.not_registered(no_age, no_gender)
        name = job.form["patient"]
        added = await job.services.add_patient(booking_number(job), NewPatient(name, age, gender))
        if added is not None:
            (await names_on_number(job))[full_name(added)] = gender  # known for the rest of the call
        job.agent.remember("patient_details", {"age": age, "gender": gender})
        return await job.agent.next_step()

    return record_new_patient


def phone_step(job: Job) -> Step:
    """The booking's number: for a new booking, the number it goes on; for a change or a cancel, the
    number the booking was made on, which finds it."""
    own = shared.own_number(job.state.caller_number)
    offer = f" Offer the number they are calling from, {own}." if own else ""
    if job.finds_booking:
        ask, urdu = "Ask on which mobile number the booking was made.", shared.ask_booked_phone(own)
    else:
        ask, urdu = "Ask for a mobile number for this booking.", shared.ask_phone(own)
    return Step(f"{ask}{offer} {common.example(urdu)}", (_phone_tool(job),))


def _phone_tool(job: Job) -> FunctionTool:
    @function_tool()
    async def record_phone(phone: str) -> str:
        """Call with the booking's mobile number, as the caller said it.

        Call it when the caller gives a number, or agrees in any words to use the number they are
        calling from (named in the last tool's result): then use that one. A sound alone (e.g. "hmm"),
        noise or cut-off words are neither: call off_script.

        Args:
            phone (str): The mobile number, e.g. 03001234567
        """
        if stale := job.agent.stale("record_phone"):
            return stale
        lines = job.agent.heard_since_asked()
        # The digits the caller said are the number, over the model's (2026-12-14: told "0300123", the 4B
        # model sent the caller's own number; spoken digits were refused)
        digits = heard.digits_said(lines[-1:]) or heard.digits_said(lines)
        number = to_local_number(digits or phone)
        if not is_mobile(number):
            return shared.NOT_MOBILE
        # 2026-12-11: told "mny lipid profile ka krwana h test" at this question, the 9B model noted the
        # caller's own number: a number not said needs a yes to the one offered, and no "no" (2026-12-14:
        # "number yaad nahi abhi")
        said = heard.words(lines)
        if not digits and (heard.says_no(lines) or not heard.says_any(said, heard.YES | heard.AGREE)):
            return (
                "The caller neither gave a number nor agreed to the one offered, so nothing is noted. Answer "
                f"what they said with its tool if it needs one (a test: add_tests), then ask again. "
                f"{job.agent.again()}"
            )
        job.agent.remember("phone", number, private=number)
        return await job.agent.next_step()

    return record_phone
