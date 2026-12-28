"""Patients, saved addresses and free visit times in memory (ADAPTER_PATIENTS=memory,
ADAPTER_HOME_SAMPLING=memory), from a seed file. For scripts/eval_bot.py: its test calls must not register
patients or addresses in Postgres (2026-12-11: a chat test registered "Huzaifa, 0 years" on the test
number), and every run must start from the same data.

`MEMORY_SEED` names a YAML file (scripts/eval/seed.yaml); without it no number has anything on it:

    patients:      {"03XXXXXXXXX": [{first_name: Usama, last_name: Kareem, sex: 1}, ...]}
    addresses:     {"03XXXXXXXXX": [{id: 1, address: "...", latitude: 31.5, longitude: 74.3}, ...]}
    free_times:    ["10:00", "11:30"]  # at any address with a map position; [] when none is left
    bookings:      {name: [{reference: "163", workflow: home_sampling, data: {...}}, ...]}

Bookings are for the request store (memory/requests.py), which loads the groups named in
`MEMORY_BOOKINGS`.
"""

from __future__ import annotations

import os
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any, Self

import yaml

from cll_bot.core.models import NewPatient, Patient, PatientAddress, TimeSlot
from cll_bot.core.phone import to_local_number

SEED = "MEMORY_SEED"


def load_seed() -> dict[str, Any]:
    """The seed file named in MEMORY_SEED; empty without one."""
    path = os.getenv(SEED, "").strip()
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {} if path else {}


class MemoryPatientLookup:
    """The seed's patients and saved addresses; patients and addresses added are kept in `added` and
    `added_addresses` and found on the number for the rest of the run."""

    def __init__(self, seed: dict[str, Any] | None = None) -> None:
        seed = seed or {}
        self._patients: dict[str, list[Patient]] = {
            number: [_patient(index, number, row) for index, row in enumerate(rows, 1)]
            for number, rows in (seed.get("patients") or {}).items()
        }
        self._addresses: dict[str, list[PatientAddress]] = {
            number: [_address(row) for row in rows] for number, rows in (seed.get("addresses") or {}).items()
        }
        self.added: list[tuple[str, NewPatient]] = []
        self.added_addresses: list[tuple[str, str, str | None]] = []

    @classmethod
    def from_env(cls) -> Self:
        return cls(load_seed())

    async def find_by_phone(self, phone: str) -> list[Patient]:
        return list(self._patients.get(to_local_number(phone) or phone, []))

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        return list(self._addresses.get(to_local_number(phone) or phone, []))

    async def add_patient(self, phone: str, patient: NewPatient) -> Patient:
        self.added.append((phone, patient))
        first, _, last = patient.name.partition(" ")
        on_number = self._patients.setdefault(phone, [])
        added = _patient(
            len(on_number) + 1,
            phone,
            {"first_name": first, "last_name": last, "sex": 1 if patient.gender == "male" else 2},
        )
        on_number.append(added)
        return added

    async def add_address(self, phone: str, address: str, landmark: str | None = None) -> PatientAddress:
        self.added_addresses.append((phone, address, landmark))
        on_number = self._addresses.setdefault(phone, [])
        added = PatientAddress(id=1000 + len(self.added_addresses), address=address, landmark=landmark)
        on_number.append(added)
        return added

    async def close(self) -> None:
        pass


class MemoryHomeSampling:
    """The seed's free times, the same at every address with a map position and on every day."""

    def __init__(self, seed: dict[str, Any] | None = None) -> None:
        times = (seed or {}).get("free_times") or []
        self._slots = [
            TimeSlot(id=index, time=time.fromisoformat(str(at))) for index, at in enumerate(times, 1)
        ]
        self.asked: list[tuple[int, date]] = []

    @classmethod
    def from_env(cls) -> Self:
        return cls(load_seed())

    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        """As Fleet: today's times already past are left out."""
        if address.latitude is None or address.longitude is None:
            raise ValueError("The address has no map position")
        self.asked.append((address.id, day))
        now = datetime.now()
        return [slot for slot in self._slots if day != now.date() or slot.time > now.time()]

    async def close(self) -> None:
        pass


def _patient(index: int, number: str, row: dict[str, Any]) -> Patient:
    return Patient(
        id=int(row.get("id", index)),
        patient_number=str(row.get("patient_number", f"MEM-{index}")),
        first_name=str(row["first_name"]),
        last_name=row.get("last_name"),
        age_sex=row.get("age_sex"),
        phone=number,
        date_registered=datetime(2026, 1, 1, 0, 0, index),
        sex=row.get("sex"),
    )


def _address(row: dict[str, Any]) -> PatientAddress:
    def position(key: str) -> Decimal | None:
        value = row.get(key)
        return None if value is None else Decimal(str(value))

    return PatientAddress(
        id=int(row["id"]),
        address=str(row["address"]),
        latitude=position("latitude"),
        longitude=position("longitude"),
        landmark=row.get("landmark"),
    )
