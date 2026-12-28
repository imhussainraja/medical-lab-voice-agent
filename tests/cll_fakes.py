"""Fakes of the ports CLL's designs use: a few tests and doctors, Fleet's patients, addresses and free
times (or Fleet down), and a request store in memory."""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Any

from cll_bot.adapters.memory.requests import MemoryRequestStore
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import (
    Candidate,
    NewPatient,
    Patient,
    PatientAddress,
    ResolveResult,
    TimeSlot,
)
from cll_bot.core.resolve import ResolveConfig, classify

CALLER = "03001234567"
TESTS = [
    {"id": "8", "name": "Blood C/E (Complete, CBC)", "synonyms": "CBC", "rate": "900", "is_fasting": "FALSE",
     "can_add": "TRUE", "report_days": "DAILY", "why": "To screen for anaemia and infection.",
     "preparation_needed": "None", "test_gender_translation": "Male,Female"},
    {"id": "217", "name": "Lipid Profile", "synonyms": "Lipid", "rate": "2,700", "is_fasting": "TRUE",
     "can_add": "TRUE", "report_days": "DAILY", "why": "To assess the risk of heart disease",
     "preparation_needed": "Follow your doctor's advice.", "test_gender_translation": "Male,Female"},
    {"id": "999", "name": "Bone Marrow Biopsy", "synonyms": "", "rate": "15000", "is_fasting": "FALSE",
     "can_add": "FALSE", "report_days": "7", "test_gender_translation": "Male,Female"},
    {"id": "300", "name": "Pap Smear", "synonyms": "Pap", "rate": "3,000", "is_fasting": "FALSE",
     "can_add": "TRUE", "report_days": "3", "test_gender_translation": "Female"},
    # "vitamin" and "thyroid" each match two tests
    {"id": "401", "name": "Vitamin D Total", "synonyms": "", "rate": "3,500", "is_fasting": "FALSE",
     "can_add": "TRUE", "report_days": "DAILY", "test_gender_translation": "Male,Female"},
    {"id": "402", "name": "Vitamin B12", "synonyms": "", "rate": "2,000", "is_fasting": "FALSE",
     "can_add": "TRUE", "report_days": "DAILY", "test_gender_translation": "Male,Female"},
    {"id": "501", "name": "Thyroid Profile", "synonyms": "", "rate": "2,200", "is_fasting": "FALSE",
     "can_add": "TRUE", "report_days": "DAILY", "test_gender_translation": "Male,Female"},
    {"id": "502", "name": "Thyroid Antibodies", "synonyms": "", "rate": "4,000", "is_fasting": "FALSE",
     "can_add": "TRUE", "report_days": "DAILY", "test_gender_translation": "Male,Female"},
]  # fmt: skip
DHA, JOHAR = "DHA Phase 6 Lahore", "Johar Town, Lahore"
DOCTORS = [
    {"doctor_name": "Dr. Sara Nawaz", "department": "Gynaecology", "area": DHA, "fee": "2,500",
     "designation": "Consultant Gynaecologist", "appointment_type": "Appointment Based",
     "timing": "08:00 PM – 10:00 PM", "days": "Mon to Sat", "status": "Available", "address": "30-MB DHA"},
    {"doctor_name": "Dr. Asma Anwar", "department": "Gynaecology", "area": DHA, "fee": "3,000",
     "designation": "Consultant Gynaecologist", "appointment_type": "Appointment Based",
     "timing": "10:00 AM – 12:00 PM", "days": "Mon to Sat", "status": "Available", "address": "30-MB DHA"},
    {"doctor_name": "Dr. Huma Ali", "department": "Gynaecology", "area": JOHAR, "fee": "2,000",
     "designation": "Gynaecologist", "appointment_type": "Walk-in", "timing": "05:00 PM – 07:00 PM",
     "days": "Mon to Fri", "status": "", "address": "Block G Johar Town"},
    {"doctor_name": "Dr. Kamran Butt", "department": "Dermatology", "area": JOHAR, "fee": "2,000",
     "designation": "Dermatologist", "appointment_type": "Appointment Based", "timing": "06:00 PM – 08:00 PM",
     "days": "Mon to Sat", "status": "Available", "address": "Block G Johar Town"},
    {"doctor_name": "Dr. Sultan Anwar", "department": "General Physician", "area": DHA, "fee": "",
     "designation": "General Physician", "appointment_type": "On Call", "timing": "—", "days": "Mon to Sat",
     "status": "On Leave", "address": "30-MB DHA"},
]  # fmt: skip
ENTITIES = {  # entity -> (rows, key columns, name column, searched columns)
    "test": (TESTS, ("id",), "name", ("name", "synonyms")),
    "doctor": (DOCTORS, ("area", "doctor_name"), "doctor_name", ("doctor_name",)),
    "specialty": (DOCTORS, ("department",), "department", ("department",)),
    "doctor_branch": (DOCTORS, ("area",), "area", ("area",)),
}


def _id(row: Mapping[str, Any], key: tuple[str, ...]) -> str:
    return json.dumps([row[column] for column in key], ensure_ascii=False)


def _score(query: str, text: str) -> float:
    query, text = query.casefold().strip(), text.casefold()
    if not text:
        return 0.0
    if query == text or query in text.split() or (len(query) > 3 and query in text):
        return 0.95
    return SequenceMatcher(None, query, text).ratio()


class FakeKnowledge:
    """The knowledge base over the rows above, matched like the Postgres one decides (core/resolve)."""

    async def resolve(self, entity: str, text: str) -> ResolveResult:
        rows, key, name, searched = ENTITIES[entity]
        best: dict[str, Candidate] = {}
        for row in rows:
            score = max(_score(text, row[column]) for column in searched)
            candidate = Candidate(_id(row, key), row[name], score)
            if candidate.id not in best or best[candidate.id].score < score:
                best[candidate.id] = candidate
        return classify(text, best.values(), ResolveConfig())

    async def facts(self, entity: str, id: str, fields: list[str]) -> dict[str, Any]:
        rows, key, _, _ = ENTITIES[entity]
        row = next((row for row in rows if _id(row, key) == id), None)
        return {field: row.get(field, "") for field in fields} if row else {}

    async def find(
        self, entity: str, where: Mapping[str, str], unless: Mapping[str, Collection[str]] | None = None
    ) -> list[Candidate]:
        rows, key, name, _ = ENTITIES[entity]
        excluded = {field: {value.casefold() for value in values} for field, values in (unless or {}).items()}
        found = {
            _id(row, key): Candidate(_id(row, key), row[name], 1.0)
            for row in rows
            if all(row[field] == value for field, value in where.items())
            and not any(row[field].strip().casefold() in values for field, values in excluded.items())
        }
        return sorted(found.values(), key=lambda candidate: candidate.name)

    async def close(self) -> None:
        pass


def _patient(id: int, first: str, last: str, registered: str, sex: int | None = 1) -> Patient:
    return Patient(
        id=id, patient_number=f"P-{id}", first_name=first, last_name=last, phone=CALLER,
        date_registered=datetime.fromisoformat(registered), sex=sex,
    )  # fmt: skip


class FakeFleet:
    """Fleet's patients, saved addresses and free times: some for CALLER, none for any other number;
    patients added are only noted."""

    def __init__(self) -> None:
        self.asked: list[tuple[int, date]] = []  # (address id, day) of each free-times request
        self.added: list[tuple[str, NewPatient]] = []  # (number, patient) of each patient added
        self.numbers: list[str] = []  # each number whose patients were asked
        # (number, address, landmark) of each address added
        self.added_addresses: list[tuple[str, str, str | None]] = []

    async def find_by_phone(self, phone: str) -> list[Patient]:
        self.numbers.append(phone)
        if phone != CALLER:
            return []
        return [
            _patient(1, "Test", "Caller", "2025-01-01"),
            _patient(2, "Test", "Caller", "2026-01-01"),  # the same person registered again
            _patient(3, "Other", ".", "2024-01-01", sex=2),  # a woman
        ]

    async def add_patient(self, phone: str, patient: NewPatient) -> Patient:
        self.added.append((phone, patient))
        first, _, last = patient.name.partition(" ")
        return _patient(100 + len(self.added), first, last, "2026-11-27")

    async def add_address(self, phone: str, address: str, landmark: str | None = None) -> PatientAddress:
        self.added_addresses.append((phone, address, landmark))
        # no map position
        return PatientAddress(id=900 + len(self.added_addresses), address=address, landmark=landmark)

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        if phone != CALLER:
            return []
        return [
            PatientAddress(
                id=7, address="House 1 DHA", latitude=Decimal("31.47"), longitude=Decimal("74.40")
            ),
            PatientAddress(id=8, address="Flat 2 Gulberg"),  # no map position
        ]

    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        self.asked.append((address.id, day))
        return [TimeSlot(id=11, time=time(10, 0)), TimeSlot(id=12, time=time(11, 30))]

    async def close(self) -> None:
        pass


class SameFirstName(FakeFleet):
    """Two patients on the number with one first name."""

    async def find_by_phone(self, phone: str) -> list[Patient]:
        return [_patient(1, "Ali", "Khan", "2025-01-01"), _patient(2, "Ali", "Raza", "2025-02-01")]


class NoPatients(FakeFleet):
    async def find_by_phone(self, phone: str) -> list[Patient]:
        return []


class FleetDown:
    """Fleet while it fails (as on 2026-11-10: Cloudflare 525)."""

    async def find_by_phone(self, phone: str) -> list[Patient]:
        raise EndpointError("Fleet GET /services/searchpatient/{phone}: HTTP 525")

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        raise EndpointError("Fleet GET /services/patientaddress/{phone}: HTTP 525")

    async def add_patient(self, phone: str, patient: NewPatient) -> Patient:
        raise EndpointError("Fleet: no patient registration API is known yet")

    async def add_address(self, phone: str, address: str, landmark: str | None = None) -> PatientAddress:
        raise EndpointError("Fleet: no API to save an address is known yet")

    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        raise EndpointError("Fleet GET /services/timeslots: HTTP 525")

    async def close(self) -> None:
        pass


FakeRequests = MemoryRequestStore  # the request store in memory; references count from 1042


def ports(fleet: Any = None) -> dict[str, Any]:
    """The four ports a CLL conversation needs; `fleet` replaces Fleet (e.g. FleetDown())."""
    fleet = fleet or FakeFleet()
    return {
        "knowledge": FakeKnowledge(),
        "patients": fleet,
        "home_sampling": fleet,
        "requests": FakeRequests(),
    }
