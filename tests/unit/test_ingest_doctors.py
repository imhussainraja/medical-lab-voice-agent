from __future__ import annotations

from pathlib import Path

import pytest

from cll_bot.ingest.doctors import (
    DOCTOR_FIELDS,
    HEADERS,
    WIDTH,
    DoctorFormatError,
    parse,
    parse_file,
)

PAD = [""] * 20  # the export pads rows with empty columns
HEADER = ["Sr.", *(accepted[0] for accepted in HEADERS[1:])]
NOTES_HEADER = [*HEADER[:9], "Notes", *HEADER[10:]]


def row(*cells: str) -> list[str]:
    return [*cells, *[""] * (WIDTH - len(cells)), *PAD]


def doctor(sr: str, name: str, **values: str) -> list[str]:
    cells = dict.fromkeys(DOCTOR_FIELDS, "") | {"sr": sr, "doctor_name": name} | values
    return [*(cells[field] for field in DOCTOR_FIELDS), *PAD]


SAMPLE = [
    row("Doctor Directory & Clinic Schedule "),
    row(),
    row(),
    [*HEADER, *PAD],
    doctor("1", "Dr. Sara Nawaz", fee="2,500", timing="08:00 PM – 10:00 PM", days="Mon to Sat"),
    row(),
    [*NOTES_HEADER, *PAD],
    doctor("1", "Dr. A", timing="Mon–Fri: 03:00 PM – 05:00 PM\nSat: 02:00 PM – 04:00 PM", status="—"),
    row(),
    doctor("1", "Dr. B", fee="2500", area="Johar Town, Lahore"),  # a block without its own header
]


def test_headers_cover_every_doctor_field():
    assert len(HEADERS) == len(DOCTOR_FIELDS)


def test_keeps_only_doctor_rows_from_every_block():
    assert [d.doctor_name for d in parse(SAMPLE)] == ["Dr. Sara Nawaz", "Dr. A", "Dr. B"]


def test_values_are_kept_exactly_as_written():
    sara, a, b = parse(SAMPLE)

    assert (sara.sr, sara.fee, sara.timing) == ("1", "2,500", "08:00 PM – 10:00 PM")
    assert (a.timing, a.status) == ("Mon–Fri: 03:00 PM – 05:00 PM\nSat: 02:00 PM – 04:00 PM", "—")
    assert (b.fee, b.area, b.comments) == ("2500", "Johar Town, Lahore", "")


def test_reads_utf8_file_with_bom(tmp_path: Path):
    path = tmp_path / "doctors.csv"
    lines = [
        ",".join(HEADER),
        ",".join(doctor("1", "Dr. A", timing="06:00 PM – 08:00 PM", status="—")[:WIDTH]),
    ]
    path.write_text("\n".join(lines), encoding="utf-8-sig")

    [a] = parse_file(path)

    assert (a.sr, a.timing, a.status) == ("1", "06:00 PM – 08:00 PM", "—")


def test_rejects_unknown_header():
    bad = [row("Title"), ["Sr.", "Dept", *HEADER[2:], *PAD]]
    with pytest.raises(DoctorFormatError, match="department"):
        parse(bad)


def test_rejects_doctor_row_before_any_header():
    with pytest.raises(DoctorFormatError, match="before any header"):
        parse([row("Title"), doctor("1", "Dr. X")])


def test_rejects_data_beyond_known_columns():
    with pytest.raises(DoctorFormatError, match="beyond column"):
        parse([[*HEADER, *PAD], [*doctor("1", "Dr. X")[:WIDTH], "", "surprise"]])


@pytest.mark.parametrize(
    "bad_row",
    [row("", "Gynaecology", "Dr. Without Sr"), row("A title line between blocks")],
)
def test_rejects_unrecognised_rows(bad_row: list[str]):
    with pytest.raises(DoctorFormatError, match="unrecognised"):
        parse([[*HEADER, *PAD], bad_row])
