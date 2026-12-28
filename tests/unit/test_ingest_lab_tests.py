from __future__ import annotations

import pytest

from cll_bot.ingest.lab_tests import HEADERS, TEST_FIELDS, LabTestFormatError, parse


def make_row(test_id: str, name: str, **values: str) -> list[str]:
    cells = dict.fromkeys(TEST_FIELDS, "") | {"id": test_id, "name": name} | values
    return [cells[field] for field in TEST_FIELDS]


SAMPLE = [
    list(HEADERS),
    make_row("5", "Urine C/E (Complete, Analysis)", rate="650", test_gender_translation="Male,Female"),
    [""] * len(HEADERS),
    make_row("16", "CBC ", is_fasting="FALSE", when="On admission to a hospital; ...", service_charges="0"),
]


def test_headers_cover_every_test_field():
    assert len(HEADERS) == len(TEST_FIELDS)


def test_values_are_kept_exactly_as_written():
    urine, cbc = parse(SAMPLE)

    assert (urine.id, urine.name, urine.rate) == (5, "Urine C/E (Complete, Analysis)", "650")
    assert urine.test_gender_translation == "Male,Female"
    assert (cbc.id, cbc.name, cbc.is_fasting, cbc.service_charges) == (16, "CBC ", "FALSE", "0")
    assert cbc.when == "On admission to a hospital; ..."
    assert cbc.synonyms == ""


def test_rejects_unknown_header():
    with pytest.raises(LabTestFormatError, match="header"):
        parse([["ID", "Code", "Title", *HEADERS[3:]]])


def test_rejects_empty_file():
    with pytest.raises(LabTestFormatError, match="header"):
        parse([])


def test_rejects_rows_with_a_different_width():
    with pytest.raises(LabTestFormatError, match="row 2: 24 columns"):
        parse([list(HEADERS), [*make_row("5", "CBC"), "surprise"]])


@pytest.mark.parametrize("bad_id", ["", "007", "5a", " 5"])
def test_rejects_ids_that_are_not_plain_numbers(bad_id: str):
    with pytest.raises(LabTestFormatError, match="not a plain number"):
        parse([list(HEADERS), make_row(bad_id, "CBC")])


def test_rejects_duplicate_ids():
    with pytest.raises(LabTestFormatError, match="row 3: ID 5 already used on row 2"):
        parse([list(HEADERS), make_row("5", "CBC"), make_row("5", "ESR")])
