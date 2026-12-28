"""Shared data types. Pure Python: no imports from adapters or any vendor library."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal


@dataclass(frozen=True)
class ControlEvent:
    kind: Literal["transfer", "hangup", "sms"]
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TurnResult:
    reply: str
    interruptible: bool = True
    events: list[ControlEvent] = field(default_factory=list)


class ResolveStatus(StrEnum):
    RESOLVED = "resolved"
    CONFIRM = "confirm"
    AMBIGUOUS = "ambiguous"
    NONE = "none"


@dataclass(frozen=True)
class Candidate:
    id: str
    name: str
    score: float


@dataclass(frozen=True)
class ResolveResult:
    status: ResolveStatus
    candidates: list[Candidate] = field(default_factory=list)


@dataclass(frozen=True)
class Passage:
    text: str
    source: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Doctor:
    """One doctor row of the doctor CSV, every value kept exactly as in the source.

    Fields follow the source columns in order (Sr., Department, ... Comments). "status" is the
    column headed "Status" in some blocks of the file and "Notes" in others.
    """

    sr: str
    department: str
    doctor_name: str
    designation: str
    qualifications: str
    appointment_type: str
    fee: str
    timing: str
    days: str
    status: str
    appointment_contact: str
    area: str
    address: str
    comments: str


@dataclass(frozen=True)
class LabTest:
    """One row of the home-sampling test list, every value kept exactly as in the source.

    Fields follow the source columns in order (ID, Code, Name, ... ServiceCharges). ID is the
    unique test number, so it is held as a number; everything else is the source text.
    """

    id: int
    code: str
    name: str
    synonyms: str
    test_days: str
    report_days: str
    rate: str
    report_date: str
    test_date: str
    test_gender_translation: str
    is_fasting: str
    can_add: str
    when: str
    why: str
    requirement: str
    when_requested: str
    what_tested: str
    preparation_needed: str
    how_used: str
    anything_else: str
    protocol: str
    disclaimer: str
    service_charges: str


@dataclass(frozen=True, kw_only=True)
class Patient:
    """A patient registered in the lab system. One phone number can have many patients (a family).

    Fields the lab system may leave out or send as null default to None; values are as it returns them.
    """

    id: int
    patient_number: str  # e.g. "1001-26-20210001"
    first_name: str
    last_name: str | None = None
    father_husband_name: str | None = None
    age_sex: str | None = None  # display text, e.g. "26 Y(s)/ Male "
    nic: str | None = None
    phone: str
    card_number: str | None = None
    date_registered: datetime | None = None
    date_of_birth: date | None = None
    location: int | None = None  # registering center's code
    center: str | None = None  # registering center's name
    sex: int | None = None  # lab system code: 1 = male, 0 = not specified
    user_id: str | None = None
    email: str | None = None


@dataclass(frozen=True)
class NewPatient:
    """A patient to register, as the caller told: the name, the age in years and the gender."""

    name: str
    age: int
    gender: Literal["male", "female"]


@dataclass(frozen=True, kw_only=True)
class PatientAddress:
    """An address saved in the lab system for a phone number, with its map position.

    Fields the lab system may leave out or send as null default to None; values are as it returns them.
    Coordinates are Decimal so the stored digits ("31.512600") are kept exactly.
    """

    id: int
    customer: int | None = None  # the lab system's customer account for the number, not a patient id
    address: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    verified: bool | None = None
    verified_at: datetime | None = None
    is_valid: bool | None = None
    created: datetime | None = None
    modified: datetime | None = None
    google_address: str | None = None
    google_latitude: Decimal | None = None
    google_longitude: Decimal | None = None
    # Ours, not the lab system's: a landmark near the house, given with an address the bot added (the user,
    # 2026-12-03)
    landmark: str | None = None


@dataclass(frozen=True, kw_only=True)
class SavedAddress(PatientAddress):
    """A PatientAddress with its mobile number, which the lab system's answer leaves out."""

    mobile: str  # local form, "03009999999"


@dataclass(frozen=True)
class TimeSlot:
    """An open home-sampling visit time on the day that was asked for."""

    id: int  # the lab system's slot id, needed when booking
    time: time


class RequestStatus(StrEnum):
    """Where a kept request stands (the user, 2026-12-01: a cancelled booking is kept, marked cancelled)."""

    OPEN = "open"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class StoredRequest:
    """A request kept in the request store: its reference (read out to the caller) and its data."""

    reference: str
    data: dict[str, Any]
    status: RequestStatus = RequestStatus.OPEN
