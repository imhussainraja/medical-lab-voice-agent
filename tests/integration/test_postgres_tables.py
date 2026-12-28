"""Every TableWriter stores its source rows unchanged, in a table of the model's columns."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from dataclasses import astuple, dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from rows import make_row

from cll_bot.adapters.postgres._sql import quote
from cll_bot.adapters.postgres._table import TableWriter
from cll_bot.adapters.postgres.database import Database
from cll_bot.adapters.postgres.doctors import PostgresDoctors
from cll_bot.adapters.postgres.lab_tests import PostgresLabTests
from cll_bot.adapters.postgres.migrate import migrate
from cll_bot.adapters.postgres.patients import PostgresPatientAddresses, PostgresPatients
from cll_bot.core.models import Patient, SavedAddress


@dataclass(frozen=True)
class Case:
    writer: type[TableWriter[Any]]
    rows: list[Any]
    extra_columns: tuple[str, ...] = ()  # table columns that are not source columns


CASES = {
    "doctors": Case(
        PostgresDoctors,
        [
            make_row(PostgresDoctors, "1", doctor_name="Dr. A", fee="2,500", status="—"),
            make_row(PostgresDoctors, "1", doctor_name="Dr. B "),  # sr repeats across blocks
            make_row(PostgresDoctors, "2", doctor_name="Dr. C"),
        ],
    ),
    "lab_tests": Case(
        PostgresLabTests,
        [
            make_row(
                PostgresLabTests, 5, name="Urine C/E (Complete, Analysis)", when="Before surgery", rate="650"
            ),
            make_row(PostgresLabTests, 16, name="CBC "),
        ],
        extra_columns=("loaded_at",),
    ),
    "patients": Case(
        PostgresPatients,
        [
            Patient(
                id=20211800,
                patient_number="1001-26-20211800",
                first_name="Ali",
                age_sex="26 Y(s)/ Male ",
                nic="",
                phone="03000000000",
                date_registered=datetime(2026, 7, 21, 18, 37),
                date_of_birth=date(2000, 10, 2),
                location=1001,
                sex=1,
            ),
            Patient(id=20211801, patient_number="1001-26-20211801", first_name="Sara", phone="03000000000"),
        ],
        extra_columns=("added_by_bot",),
    ),
    "patient_addresses": Case(
        PostgresPatientAddresses,
        [
            SavedAddress(
                id=501,
                customer=9001,
                address="House 1, Street 2, Lahore ",
                latitude=Decimal("31.512600"),
                longitude=Decimal("74.343200"),
                verified=True,
                created=datetime(2026, 7, 6, 9, 44, 17, 469082, tzinfo=UTC),
                mobile="03000000000",
            ),
            SavedAddress(id=501, address="Office", mobile="03111111111"),  # an id under another number
        ],
        extra_columns=("added_by_bot",),
    ),
}


@pytest.fixture(params=CASES.values(), ids=CASES.keys())
def case(request: pytest.FixtureRequest) -> Case:
    return request.param


@pytest.fixture
async def writer(isolated_database: Database, case: Case) -> AsyncIterator[TableWriter[Any]]:
    await migrate(isolated_database)
    yield case.writer(isolated_database)


async def stored(writer: TableWriter[Any], database: Database) -> list[tuple]:
    pool = await database.pool()
    rows = await pool.fetch(
        f"SELECT {', '.join(quote(c) for c in writer.columns)} FROM {quote(writer.table)}"
    )
    return unordered(tuple(row) for row in rows)


def unordered(rows: Iterable[tuple]) -> list[tuple]:
    """Rows in a fixed order: the table keeps none. By repr, as a column may hold None and values."""
    return sorted(rows, key=repr)


async def test_table_columns_are_the_model_fields(
    writer: TableWriter[Any], isolated_database: Database, case: Case
):
    pool = await isolated_database.pool()
    columns = await pool.fetch(
        "SELECT column_name FROM information_schema.columns"
        " WHERE table_schema = current_schema() AND table_name = $1 ORDER BY ordinal_position",
        writer.table,
    )

    # As a set: a column added later (patient_addresses.landmark, 0014) lands at the end of the table, and
    # rows are written and read by column name
    names = [row["column_name"] for row in columns]
    assert len(names) == len(set(names)) and set(names) == {*writer.columns, *case.extra_columns}


async def test_stores_rows_unchanged(writer: TableWriter[Any], isolated_database: Database, case: Case):
    await writer.replace(case.rows)

    assert await stored(writer, isolated_database) == unordered(astuple(row) for row in case.rows)


async def test_reload_replaces_previous_load(
    writer: TableWriter[Any], isolated_database: Database, case: Case
):
    await writer.replace(case.rows)
    await writer.replace(case.rows[1:2])

    assert await stored(writer, isolated_database) == [astuple(case.rows[1])]
