from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import pytest

from cll_bot.ingest._json import JsonFormatError
from cll_bot.ingest.patients import KEYS, PATIENT_FIELDS, parse, parse_file

# Fleet's patient search answer, made-up values.
FLEET_PATIENT = {
    "id": 20211800,
    "patientNumber": "1001-26-20211800",
    "firstName": "Ali",
    "lastName": "Raza",
    "fhname": "Raza",
    "ageSex": "26 Y(s)/ Male ",
    "nic": "",
    "phone": "03000000000",
    "cardNumber": None,
    "dateRegistered": "2026-07-21T18:37:00",
    "dateOfBirth": "2000-10-02T00:00:00",
    "location": 1001,
    "center": "Lahore:- HEAD OFFICE:10-Main Road,",
    "sex": 1,
    "userId": "",
    "email": "ali@example.com",
}


def test_keys_cover_every_patient_field():
    assert len(KEYS) == len(PATIENT_FIELDS)


def test_values_are_kept_exactly_as_delivered():
    (patient,) = parse([FLEET_PATIENT])

    assert (patient.id, patient.patient_number, patient.first_name) == (20211800, "1001-26-20211800", "Ali")
    assert (patient.father_husband_name, patient.age_sex, patient.nic) == ("Raza", "26 Y(s)/ Male ", "")
    assert (patient.phone, patient.card_number, patient.user_id) == ("03000000000", None, "")
    assert patient.date_registered == datetime(2026, 7, 21, 18, 37)
    assert patient.date_of_birth == date(2000, 10, 2)
    assert (patient.location, patient.sex) == (1001, 1)
    assert patient.center == "Lahore:- HEAD OFFICE:10-Main Road,"


def test_keys_fleet_may_leave_out_are_none():
    (patient,) = parse([{"id": 1, "patientNumber": "1", "firstName": "Ali", "phone": "03000000000"}])

    assert patient.last_name is None and patient.date_of_birth is None


def test_reads_a_saved_response(tmp_path: Path):
    path = tmp_path / "patients.json"
    path.write_text(json.dumps([FLEET_PATIENT, FLEET_PATIENT | {"id": 2, "firstName": "Sara"}]), "utf-8")

    assert [p.first_name for p in parse_file(path)] == ["Ali", "Sara"]


def test_rejects_unknown_key():
    with pytest.raises(JsonFormatError, match="unknown keys \\['bloodGroup'\\]"):
        parse([FLEET_PATIENT | {"bloodGroup": "B+"}])


def test_rejects_missing_required_key_without_showing_values():
    bad = {key: value for key, value in FLEET_PATIENT.items() if key != "phone"}

    with pytest.raises(JsonFormatError, match=r"0\.phone: missing") as error:
        parse([bad])
    assert "Ali" not in str(error.value)


@pytest.mark.parametrize("data", [{"id": 1}, ["not an object"]])
def test_rejects_other_shapes(data: object):
    with pytest.raises(JsonFormatError):
        parse(data)
