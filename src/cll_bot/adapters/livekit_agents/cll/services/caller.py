"""The caller, from the lab system: patients and saved addresses on the number, free times (Fleet).

A job can do without these, so a failing lab system gives an empty answer (`Reporting`): the caller is
then asked, not handed to a person.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from typing import Literal

from cll_bot.adapters.livekit_agents.cll.services._reporting import Reporting
from cll_bot.core.models import NewPatient, Patient, PatientAddress, TimeSlot
from cll_bot.core.phone import is_mobile, to_local_number
from cll_bot.core.ports.home_sampling import HomeSampling
from cll_bot.core.ports.patients import PatientLookup
from cll_bot.core.text import closeness, tokens

Gender = Literal["male", "female"]
# How near each word said must be to a word of a registered name for the name to match: "osama" and
# "usama" 0.8, "hamxa" and "hamza" 0.8, but "raza" and "hamza" 0.67 (no match). Words of one length one
# letter apart match too ("aly" and "ali", 0.67).
NAME_MATCH = 0.75
VOWELS = set("aeiouy")  # "y" too: "ayesha" and "aisha"
# Fleet's sex codes (the user, 2026-12-01: female 2 is right)
SEX_CODES: dict[int, Gender] = {1: "male", 2: "female"}
# Tries of the saved-address lookup (the user, 2026-11-24: a call asked for an address although Fleet
# has one on the number).
ADDRESS_TRIES = 2


class Caller(Reporting):
    patients: PatientLookup
    home_sampling: HomeSampling

    async def patients_on(self, number: str | None) -> dict[str, Gender | None]:
        """Each distinct name registered on the number, newest registration first, with the patient's
        gender (None when the lab system does not say)."""
        if not number:
            return {}
        found = await self._optional(
            lambda: self.patients.find_by_phone(number), [], "patients on the number"
        )
        names: dict[str, tuple[str, Gender | None]] = {}
        for patient in sorted(found, key=lambda p: p.date_registered or datetime.min, reverse=True):
            name = full_name(patient)
            names.setdefault(name.casefold(), (name, gender_of(patient)))
        return dict(names.values())

    async def add_patient(self, number: str | None, patient: NewPatient) -> Patient | None:
        """Register a new patient on the booking's mobile number (the user, 2026-11-27). None without a
        mobile number or when the lab system fails: the booking goes on without it."""
        mobile = to_local_number(number)
        if not is_mobile(mobile):
            return None
        return await self._optional(
            lambda: self.patients.add_patient(mobile, patient), None, "adding the patient"
        )

    async def add_address(
        self, number: str | None, address: str, landmark: str | None = None
    ) -> PatientAddress | None:
        """Save a new address, with its landmark, on the booking's mobile number (the user, 2026-11-27 and
        2026-12-03). None without a mobile number or when the lab system fails: the booking goes on
        without it."""
        mobile = to_local_number(number)
        if not is_mobile(mobile):
            return None
        return await self._optional(
            lambda: self.patients.add_address(mobile, address, landmark), None, "adding the address"
        )

    async def saved_addresses(self, number: str | None) -> list[PatientAddress]:
        if not number:
            return []
        found = await self._optional(
            lambda: self.patients.find_addresses(number), [], "saved addresses", tries=ADDRESS_TRIES
        )
        return [address for address in found if (address.address or "").strip()]

    async def free_times(self, address: PatientAddress, day: date) -> list[TimeSlot] | None:
        """The open visit times; None when they cannot be asked (no map position, or the system fails)."""
        if address.latitude is None or address.longitude is None:
            return None
        return await self._optional(lambda: self.home_sampling.time_slots(address, day), None, "free times")


def match_name(said: str, registered: Iterable[str]) -> list[str]:
    """The registered names the name said can mean (the user, 2026-12-03), closest first: those whose
    words take in every word said, the same or a close spelling (case, spacing and dots aside), so a part
    of a name ("usama" for "Usama Kareem"), the last name alone and a misspelling ("Osama") match. Empty
    when none does: a new patient, or the name said again."""
    words = tokens(said)
    scores = {name: _name_closeness(words, tokens(name)) for name in registered} if words else {}
    matching = [name for name, score in scores.items() if score > 0]
    return sorted(matching, key=lambda name: (scores[name], is_full_name(said, name)), reverse=True)


def is_full_name(said: str, name: str) -> bool:
    """Whether the name said is this registered name in full, case, spacing and dots aside."""
    return tokens(said) == tokens(name)


def _name_closeness(words: list[str], known: list[str]) -> float:
    """The mean closeness of the words said to the name's words; 0 when a word is near none of them."""
    best = [max((_nearness(word, other) for other in known), default=0.0) for word in words]
    return sum(best) / len(best) if min(best) >= NAME_MATCH else 0.0


def _nearness(word: str, other: str) -> float:
    """The closeness of two words, with words of one length one letter apart, and words that sound the
    same (2026-12-14: "Aisha" and "Ayesha", 0.73), counted near."""
    one_apart = len(word) == len(other) and sum(a != b for a, b in zip(word, other, strict=True)) == 1
    alike = one_apart or sounds_like(word, other)
    return max(closeness(word, other), NAME_MATCH if alike else 0.0)


def sounds_like(word: str, other: str) -> bool:
    """Whether two names sound the same as Roman Urdu spells them: the same consonants in the same
    order, a vowel or none first ("aisha" and "ayesha", "usman" and "osman", "muhammad" and "mohamad");
    "raza" and "hamza" do not."""
    key, other_key = _sound(word), _sound(other)
    return len(key) >= 2 and key == other_key


def _sound(word: str) -> str:
    """A name's consonants in order, doubled letters once, with "a" for a vowel first."""
    if not word.isalpha():
        return word
    first = "a" if word[0] in VOWELS else word[0]
    rest = [letter for letter in word[1:] if letter not in VOWELS]
    once = [letter for index, letter in enumerate(rest) if not index or letter != rest[index - 1]]
    return first + "".join(once)


def full_name(patient: Patient) -> str:
    """First and last name; placeholder last names such as "." are left out."""
    return " ".join(part for part in (patient.first_name, patient.last_name or "") if part.strip(" ."))


def gender_of(patient: Patient) -> Gender | None:
    """From the sex code, else from the age and sex text ("26 Y(s)/ Female ")."""
    if patient.sex in SEX_CODES:
        return SEX_CODES[patient.sex]
    text = (patient.age_sex or "").casefold()
    return "female" if "female" in text else "male" if "male" in text else None
