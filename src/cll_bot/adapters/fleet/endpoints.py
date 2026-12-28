"""Fleet APIs used by the bot: one request dataclass and one Endpoint each."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cll_bot.adapters.fleet.http import SNAKE_CASE, Endpoint
from cll_bot.core.models import Patient, PatientAddress, TimeSlot


@dataclass(frozen=True)
class SearchPatientRequest:
    phone: str  # local form, "03009999999"; Fleet finds nothing for "92..."


SEARCH_PATIENT: Endpoint[SearchPatientRequest, list[Patient]] = Endpoint(
    "GET", "/services/searchpatient/{phone}", SearchPatientRequest, list[Patient]
)


@dataclass(frozen=True)
class PatientAddressRequest:
    mobile: str  # local form, "03009999999"


# Spelled "Comunication" by Fleet. This service uses snake_case keys.
PATIENT_ADDRESS: Endpoint[PatientAddressRequest, list[PatientAddress]] = Endpoint(
    "GET", "/Comunication/patientaddress/", PatientAddressRequest, list[PatientAddress], SNAKE_CASE
)


@dataclass(frozen=True)
class TimeSlotsRequest:
    latitude: Decimal  # sent with the address's own digits, e.g. "31.512600"
    longitude: Decimal
    date_time: date  # Fleet calls it dateTime but only the date counts; past times of today are left out


TIME_SLOTS: Endpoint[TimeSlotsRequest, list[TimeSlot]] = Endpoint(
    "GET", "/Comunication/timeslots/", TimeSlotsRequest, list[TimeSlot]
)
