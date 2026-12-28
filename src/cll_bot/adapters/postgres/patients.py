"""Our copy of Fleet's patient data: the writers that load it, and the lookup the bot reads it with and
adds new patients and addresses through."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import astuple, dataclass, fields
from datetime import UTC, date, datetime
from typing import Any, TypeVar

from cll_bot.adapters.postgres._sql import insert_sql, quote, select_sql
from cll_bot.adapters.postgres._table import TableWriter
from cll_bot.adapters.postgres.database import DB_ERRORS, PostgresAdapter
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import NewPatient, Patient, PatientAddress, SavedAddress
from cll_bot.core.phone import to_local_number

ItemT = TypeVar("ItemT")


class PostgresPatients(TableWriter[Patient]):
    """Implements the PatientWriter port. A reload replaces Fleet's rows atomically and keeps the patients
    the bot added."""

    table = "patients"
    row_type = Patient
    replaced = "NOT added_by_bot"


class PostgresPatientAddresses(TableWriter[SavedAddress]):
    """Implements the PatientAddressWriter port. A reload replaces Fleet's rows atomically and keeps the
    addresses the bot added."""

    table = "patient_addresses"
    row_type = SavedAddress
    replaced = "NOT added_by_bot"


def _by_number(writer: type[TableWriter[Any]], number_column: str, model: type[Any]) -> str:
    """Select the model's fields from a writer's table, for one number, in id order."""
    return select_sql(writer.table, [f.name for f in fields(model)], number_column, "id")


FIND_PATIENTS = _by_number(PostgresPatients, "phone", Patient)
FIND_ADDRESSES = _by_number(PostgresPatientAddresses, "mobile", PatientAddress)

# A patient the bot adds (the user, 2026-11-27): the next id after the highest, a patient number in
# Fleet's form, and the center of the user's own record. Fleet's sex code for a woman is not known yet.
NEW_LOCATION = 1001
NEW_CENTER = "Lahore:- HEAD OFFICE:10-Main Road,"
SEX_CODES = {"male": 1, "female": 2}

RowT = TypeVar("RowT")


@dataclass(frozen=True)
class Adding:
    """How the bot adds a row to a table of Fleet's data: the next id after the highest, marked
    added_by_bot. The lock makes two calls adding at once take turns, so they never get the same id;
    reads go on."""

    lock: str
    next_id: str
    insert: str

    @classmethod
    def to(cls, writer: type[TableWriter[Any]]) -> Adding:
        table = quote(writer.table)
        return cls(
            lock=f"LOCK TABLE {table} IN SHARE ROW EXCLUSIVE MODE",
            next_id=f"SELECT coalesce(max(id), 0) + 1 FROM {table}",
            insert=insert_sql(writer.table, [*writer.columns, "added_by_bot"]),
        )


ADD_PATIENT = Adding.to(PostgresPatients)
ADD_ADDRESS = Adding.to(PostgresPatientAddresses)


class PostgresPatientLookup(PostgresAdapter):
    """Implements the PatientLookup port with the patients and saved addresses loaded into Postgres."""

    async def find_by_phone(self, phone: str) -> list[Patient]:
        return await self._by_phone(FIND_PATIENTS, Patient, phone, "patients")

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        return await self._by_phone(FIND_ADDRESSES, PatientAddress, phone, "patient addresses")

    async def add_patient(self, phone: str, patient: NewPatient) -> Patient:
        number = to_local_number(phone) or phone
        return await self._add(
            ADD_PATIENT, lambda next_id: new_patient(next_id, number, patient), "a patient"
        )

    async def add_address(self, phone: str, address: str, landmark: str | None = None) -> PatientAddress:
        """Saved now, with no map position."""
        mobile = to_local_number(phone) or phone
        now = datetime.now(UTC)
        near = (landmark or "").strip() or None

        def saved(next_id: int) -> SavedAddress:
            return SavedAddress(
                id=next_id,
                address=address.strip(),
                created=now,
                modified=now,
                landmark=near,
                mobile=mobile,
            )

        added = await self._add(ADD_ADDRESS, saved, "an address")
        return PatientAddress(**{f.name: getattr(added, f.name) for f in fields(PatientAddress)})

    async def _add(self, adding: Adding, row: Callable[[int], RowT], what: str) -> RowT:
        """Add the row built for the next id; a failure is an EndpointError that never holds the values."""
        try:
            pool = await self._database.pool()
            async with pool.acquire() as conn, conn.transaction():
                await conn.execute(adding.lock)
                added = row(await conn.fetchval(adding.next_id))
                await conn.execute(adding.insert, *astuple(added), True)
        except DB_ERRORS as e:
            raise EndpointError(f"Postgres adding {what}: {type(e).__name__}") from e
        return added

    async def _by_phone(self, sql: str, model: Callable[..., ItemT], phone: str, what: str) -> list[ItemT]:
        """Rows for the number in local form; no query when there is no number."""
        local = to_local_number(phone)
        if local is None:
            return []
        try:
            pool = await self._database.pool()
            rows = await pool.fetch(sql, local)
        except DB_ERRORS as e:  # the message never holds the number
            raise EndpointError(f"Postgres {what}: {type(e).__name__}") from e
        return [model(**row) for row in rows]


def new_patient(patient_id: int, phone: str, patient: NewPatient, now: datetime | None = None) -> Patient:
    """The row of a new patient, in Fleet's forms: the first word of the name is the first name, the
    rest the last name; "30 Y(s)/ Female " (Fleet's spacing); the birth date reckoned from the age."""
    now = (now or datetime.now()).replace(microsecond=0)
    first, _, last = patient.name.strip().partition(" ")
    return Patient(
        id=patient_id,
        patient_number=f"{NEW_LOCATION}-{now:%y}-{patient_id}",
        first_name=first,
        last_name=last.strip() or None,
        age_sex=f"{patient.age} Y(s)/ {patient.gender.title()} ",
        phone=phone,
        date_registered=now,
        date_of_birth=_years_before(now.date(), patient.age),
        location=NEW_LOCATION,
        center=NEW_CENTER,
        sex=SEX_CODES[patient.gender],
    )


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February in a year without one
        return day.replace(year=day.year - years, day=28)
