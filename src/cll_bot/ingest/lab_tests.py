"""Parse the "Home Sampling Test Data (Test Unique Data)" CSV export without changing any value.

File layout: one header row, then one test per row, 23 columns. Values are kept exactly as
written (spacing, "Male,Female", "FALSE", "8-h", empty cells stay empty strings). ID must be a
plain number and unique, because it identifies the test.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import fields
from pathlib import Path

from cll_bot.core.models import LabTest
from cll_bot.ingest._csv import read_rows

TEST_FIELDS = tuple(f.name for f in fields(LabTest))

# Source header text, one per TEST_FIELDS column, in the same order.
HEADERS = (
    "ID",
    "Code",
    "Name",
    "Synonyms",
    "TestDays",
    "ReportDays",
    "Rate",
    "ReportDate",
    "TestDate",
    "TestGenderTranslation",
    "IsFasting",
    "CanAdd",
    "When",
    "Why",
    "Requirement",
    "WhenRequested",
    "WhatTested",
    "PreparationNeeded",
    "HowUsed",
    "AnythingElse",
    "Protocol",
    "Disclaimer",
    "ServiceCharges",
)
WIDTH = len(HEADERS)


class LabTestFormatError(ValueError):
    """The file does not have the expected layout; nothing is guessed."""


def parse(rows: Iterable[Sequence[str]]) -> list[LabTest]:
    rows = iter(rows)
    header = next(rows, None)
    if header is None or tuple(header) != HEADERS:
        raise LabTestFormatError(f"row 1: header is {header!r}, expected {HEADERS!r}")
    tests: list[LabTest] = []
    seen: dict[int, int] = {}  # ID -> row number
    for row_number, row in enumerate(rows, start=2):
        if not any(value.strip() for value in row):
            continue
        if len(row) != WIDTH:
            raise LabTestFormatError(f"row {row_number}: {len(row)} columns, expected {WIDTH}")
        test_id = _parse_id(row[0], row_number)
        if test_id in seen:
            raise LabTestFormatError(f"row {row_number}: ID {test_id} already used on row {seen[test_id]}")
        seen[test_id] = row_number
        tests.append(LabTest(test_id, *row[1:]))
    return tests


def parse_file(path: Path, encoding: str | None = None) -> list[LabTest]:
    return parse(read_rows(path, encoding))


def _parse_id(value: str, row_number: int) -> int:
    """Accept only a plain number, so storing it as an integer cannot change it ("007" is refused)."""
    if not value.isdecimal() or str(int(value)) != value:
        raise LabTestFormatError(f"row {row_number}: ID {value!r} is not a plain number")
    return int(value)
