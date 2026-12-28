"""The bot's patient lookup reads the patients and saved addresses loaded into Postgres."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from cll_bot.adapters.postgres.database import Database, DatabaseConfig
from cll_bot.adapters.postgres.migrate import migrate
from cll_bot.adapters.postgres.patients import (
    NEW_CENTER,
    PostgresPatientAddresses,
    PostgresPatientLookup,
    PostgresPatients,
    new_patient,
)
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import NewPatient, Patient, PatientAddress, SavedAddress

NUMBER = "03000000000"

ALI = Patient(
    id=20,
    patient_number="1001-26-20",
    first_name="Ali",
    age_sex="26 Y(s)/ Male ",
    phone=NUMBER,
    date_registered=datetime(2026, 7, 21, 18, 37),
    date_of_birth=date(2000, 10, 2),
    sex=1,
)
SARA = Patient(id=10, patient_number="1001-26-10", first_name="Sara", phone=NUMBER)
OTHER = Patient(id=30, patient_number="1001-26-30", first_name="Zara", phone="03111111111")

OFFICE = SavedAddress(
    id=501,
    address="House 1, Street 2, Lahore",
    latitude=Decimal("31.512600"),
    longitude=Decimal("74.343200"),
    created=datetime(2026, 7, 6, 9, 44, 17, 469082, tzinfo=UTC),
    mobile=NUMBER,
)
ELSEWHERE = SavedAddress(id=501, address="Elsewhere", mobile="03111111111")


@pytest.fixture
async def lookup(isolated_database: Database) -> AsyncIterator[PostgresPatientLookup]:
    await migrate(isolated_database)
    await PostgresPatients(isolated_database).replace([ALI, SARA, OTHER])
    await PostgresPatientAddresses(isolated_database).replace([OFFICE, ELSEWHERE])
    yield PostgresPatientLookup(isolated_database)


async def test_finds_every_patient_on_the_number_in_id_order(lookup: PostgresPatientLookup):
    assert await lookup.find_by_phone(NUMBER) == [SARA, ALI]


@pytest.mark.parametrize("number", ["+92 300 0000000", "923000000000", "0300-0000000"])
async def test_the_number_is_taken_in_any_form(lookup: PostgresPatientLookup, number: str):
    assert [p.first_name for p in await lookup.find_by_phone(number)] == ["Sara", "Ali"]


async def test_finds_the_saved_addresses_of_the_number_only(lookup: PostgresPatientLookup):
    [address] = await lookup.find_addresses(NUMBER)

    assert type(address) is PatientAddress
    assert address == PatientAddress(
        id=501,
        address="House 1, Street 2, Lahore",
        latitude=Decimal("31.512600"),
        longitude=Decimal("74.343200"),
        created=datetime(2026, 7, 6, 9, 44, 17, 469082, tzinfo=UTC),
    )
    assert str(address.latitude) == "31.512600"


async def test_unknown_or_missing_number_gives_nothing(lookup: PostgresPatientLookup):
    assert await lookup.find_by_phone("03222222222") == []
    assert await lookup.find_addresses("03222222222") == []
    assert await lookup.find_by_phone("") == []


async def test_adds_a_patient_with_the_next_id_and_a_patient_number_like_fleets(
    lookup: PostgresPatientLookup,
):
    usma = await lookup.add_patient("+92 300 0000000", NewPatient("  Usma  ", 25, "female"))
    ali_khan = await lookup.add_patient(NUMBER, NewPatient("Ali Khan Nawaz", 40, "male"))

    year = f"{datetime.now():%y}"
    assert (usma.id, usma.patient_number) == (31, f"1001-{year}-31")  # after the highest id, 30
    assert (usma.first_name, usma.last_name, usma.age_sex, usma.sex) == ("Usma", None, "25 Y(s)/ Female ", 2)
    assert (usma.phone, usma.location) == (NUMBER, 1001) and usma.center == NEW_CENTER
    assert usma.date_of_birth.year == datetime.now().year - 25 and usma.date_registered is not None
    assert (ali_khan.id, ali_khan.first_name, ali_khan.last_name, ali_khan.sex) == (
        32,
        "Ali",
        "Khan Nawaz",
        1,
    )
    assert await lookup.find_by_phone(NUMBER) == [SARA, ALI, usma, ali_khan]


async def test_two_calls_adding_at_once_get_different_ids(lookup: PostgresPatientLookup):
    added = await asyncio.gather(
        *(lookup.add_patient(NUMBER, NewPatient(f"P{i}", 30, "male")) for i in range(4))
    )

    assert sorted(p.id for p in added) == [31, 32, 33, 34]


async def test_a_reload_of_fleets_data_keeps_the_patients_the_bot_added(
    lookup: PostgresPatientLookup, isolated_database: Database
):
    usma = await lookup.add_patient(NUMBER, NewPatient("Usma", 25, "female"))

    await PostgresPatients(isolated_database).replace([ALI])

    assert await lookup.find_by_phone(NUMBER) == [ALI, usma]


async def test_adds_an_address_on_the_number_with_the_next_id_and_no_map_position(
    lookup: PostgresPatientLookup, isolated_database: Database
):
    added = await lookup.add_address("+92 300 0000000", "  45 B block Model Town Lahore ", " Jamia masjid ")

    assert type(added) is PatientAddress
    assert (added.id, added.address, added.latitude, added.longitude, added.landmark) == (
        502,
        "45 B block Model Town Lahore",
        None,
        None,
        "Jamia masjid",  # saved with it (the user, 2026-12-03)
    )
    assert added.created is not None
    assert await lookup.find_addresses(NUMBER) == [
        PatientAddress(**{k: v for k, v in vars(OFFICE).items() if k != "mobile"}),
        added,
    ]
    await PostgresPatientAddresses(isolated_database).replace([])  # a reload of Fleet's data keeps it
    assert await lookup.find_addresses(NUMBER) == [added]


def test_a_birthday_on_29_february_is_reckoned_on_the_28th():
    born = new_patient(1, NUMBER, NewPatient("A", 1, "male"), now=datetime(2028, 2, 29, 10, 0, 5, 7))

    assert born.date_of_birth == date(2027, 2, 28) and born.date_registered == datetime(2028, 2, 29, 10, 0, 5)


async def test_a_failing_query_is_an_endpoint_error_without_the_number(database: Database):
    # database: skips when Postgres is down. A search path with no tables makes the query fail.
    lookup = PostgresPatientLookup(
        Database(DatabaseConfig(server_settings={"search_path": "no_such_schema"}))
    )

    with pytest.raises(EndpointError, match="Postgres patients: UndefinedTableError") as error:
        await lookup.find_by_phone(NUMBER)
    assert NUMBER not in str(error.value)
    await lookup.close()


async def test_postgres_down_is_an_endpoint_error():
    lookup = PostgresPatientLookup(Database(DatabaseConfig(server_settings={"no_such_setting": "1"})))

    with pytest.raises(EndpointError):
        await lookup.find_addresses(NUMBER)
    await lookup.close()
