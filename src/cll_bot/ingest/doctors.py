"""Parse the "Doctor Consultation (Doctor Directory)" CSV export without changing any value.

File layout: a title line, then blocks of doctor rows separated by blank rows. A block may
start with a header row (first cell "Sr."); every block uses the same columns. The export pads
every row with thousands of empty columns. Only the doctor rows are kept, and their values
exactly as written (spacing, dashes, line breaks, "2,500", "—").
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import fields
from pathlib import Path

from cll_bot.core.models import Doctor
from cll_bot.ingest._csv import read_rows

HEADER_MARKER = "Sr."

DOCTOR_FIELDS = tuple(f.name for f in fields(Doctor))

# Accepted header texts, one tuple per DOCTOR_FIELDS column. Some blocks call "Status" "Notes".
HEADERS: tuple[tuple[str, ...], ...] = (
    ("Sr.",),
    ("Department",),
    ("Doctor Name",),
    ("Designation / Speciality",),
    ("Qualifications",),
    ("Appointment Type",),
    ("Fee (Rs.)",),
    ("Timing",),
    ("Days",),
    ("Status", "Notes"),
    ("Appointment Contact",),
    ("Area",),
    ("Address",),
    ("Comments",),
)
WIDTH = len(DOCTOR_FIELDS)


class DoctorFormatError(ValueError):
    """The file does not have the expected layout; nothing is guessed."""


def parse(rows: Iterable[Sequence[str]]) -> list[Doctor]:
    doctors: list[Doctor] = []
    header_seen = False
    for row_number, row in enumerate(rows, start=1):
        cells = _trim(row, row_number)
        filled = [value for value in cells if value.strip()]
        first = cells[0].strip()
        if not filled:
            continue
        if first == HEADER_MARKER:
            _check_header(cells, row_number)
            header_seen = True
        elif first.isdigit():
            if not header_seen:
                raise DoctorFormatError(f"row {row_number}: doctor row before any header row")
            doctors.append(Doctor(*cells))
        elif len(filled) == 1 and first and not header_seen:
            continue  # the file title above the first header
        else:
            raise DoctorFormatError(f"row {row_number}: unrecognised row {filled[:3]!r}")
    return doctors


def parse_file(path: Path, encoding: str | None = None) -> list[Doctor]:
    return parse(read_rows(path, encoding))


def _trim(row: Sequence[str], row_number: int) -> list[str]:
    """Drop the export's empty padding columns; fail if any of them holds data."""
    extra = [value for value in row[WIDTH:] if value.strip()]
    if extra:
        raise DoctorFormatError(f"row {row_number}: data beyond column {WIDTH}: {extra[:3]!r}")
    return [*row[:WIDTH], *[""] * (WIDTH - len(row))]


def _check_header(cells: Sequence[str], row_number: int) -> None:
    for name, accepted, value in zip(DOCTOR_FIELDS, HEADERS, cells, strict=True):
        if value.strip() not in accepted:
            raise DoctorFormatError(f"row {row_number}: column {name!r} header is {value!r}")
