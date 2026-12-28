"""The lab system's data in memory from a seed file (adapters/memory/patients.py, requests.py), for the
eval's runs: nothing written to Postgres, the same data every run."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from cll_bot.adapters.memory.patients import MemoryHomeSampling, MemoryPatientLookup
from cll_bot.adapters.memory.requests import MemoryRequestStore
from cll_bot.core.models import NewPatient, PatientAddress

SEED = """
patients:
  "03001234567":
    - {first_name: Usama, last_name: Kareem, sex: 1}
addresses:
  "03001234567":
    - {id: 1, address: "House 1 DHA", latitude: 31.5, longitude: 74.3}
free_times: ["10:00", "17:30"]
bookings:
  open:
    - reference: "163"
      workflow: home_sampling
      data: {phone: "03001234567", patient: Usama Kareem, day: "+2"}
"""


@pytest.fixture
def seeded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seed = tmp_path / "seed.yaml"
    seed.write_text(SEED, encoding="utf-8")
    monkeypatch.setenv("MEMORY_SEED", str(seed))


async def test_patients_and_addresses_come_from_the_seed_and_those_added_stay(seeded: None):
    patients = MemoryPatientLookup.from_env()

    [usama] = await patients.find_by_phone("923001234567")  # any form of the number
    assert (usama.first_name, usama.last_name, usama.sex) == ("Usama", "Kareem", 1)
    [address] = await patients.find_addresses("03001234567")
    assert address.latitude == Decimal("31.5")
    await patients.add_patient("03001234567", NewPatient("Ali Raza", 30, "male"))
    assert [p.first_name for p in await patients.find_by_phone("03001234567")] == ["Usama", "Ali"]
    assert patients.added == [("03001234567", NewPatient("Ali Raza", 30, "male"))]
    assert await patients.find_by_phone("03111111111") == []


async def test_free_times_are_the_seeds_at_an_address_with_a_map_position(seeded: None):
    fleet, address = (
        MemoryHomeSampling.from_env(),
        PatientAddress(id=1, latitude=Decimal("31.5"), longitude=Decimal("74.3")),
    )

    tomorrow = await fleet.time_slots(address, date.today() + timedelta(days=1))
    today = await fleet.time_slots(address, date.today())

    assert [f"{slot.time:%H:%M}" for slot in tomorrow] == ["10:00", "17:30"]
    now = datetime.now().time()
    assert all(slot.time > now for slot in today)  # as Fleet: today's past times are left out


async def test_the_open_bookings_named_are_loaded_with_their_day_from_today(
    seeded: None, monkeypatch: pytest.MonkeyPatch
):
    assert MemoryRequestStore.from_env().kept == {}  # none named
    monkeypatch.setenv("MEMORY_BOOKINGS", "open")

    [booking] = await MemoryRequestStore.from_env().find_open("home_sampling", "03001234567")

    assert booking.reference == "163"
    assert booking.data["day"] == (date.today() + timedelta(days=2)).isoformat()


async def test_without_a_seed_no_number_has_anything(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("MEMORY_SEED", raising=False)
    assert await MemoryPatientLookup.from_env().find_by_phone("03001234567") == []
