"""Parse a JSON file of patients in the form Fleet's patient search returns, without changing any value.

The file is a JSON list of patient objects with Fleet's keys (e.g. a saved response of
/services/searchpatient/{phone}, or several joined in one list). Strings are kept exactly as
written ("26 Y(s)/ Male "). Every key must be a known one, so nothing is dropped unseen.
"""

from __future__ import annotations

from dataclasses import fields
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from cll_bot.core.models import Patient
from cll_bot.ingest._json import check_keys, objects, read_json, validate

PATIENT_FIELDS = tuple(f.name for f in fields(Patient))

# Fleet's key for each PATIENT_FIELDS field, in the same order. Mostly camelCase; "fhname" is Fleet's own.
KEYS: tuple[str, ...] = (
    "id",
    "patientNumber",
    "firstName",
    "lastName",
    "fhname",
    "ageSex",
    "nic",
    "phone",
    "cardNumber",
    "dateRegistered",
    "dateOfBirth",
    "location",
    "center",
    "sex",
    "userId",
    "email",
)
FIELD_OF_KEY = dict(zip(KEYS, PATIENT_FIELDS, strict=True))

_PATIENTS = TypeAdapter(list[Patient])


def parse(data: Any) -> list[Patient]:
    renamed = []
    for number, item in enumerate(objects(data, "patient"), start=1):
        check_keys(item, FIELD_OF_KEY, f"patient {number}")
        renamed.append({FIELD_OF_KEY[key]: value for key, value in item.items()})
    return validate(_PATIENTS, renamed)


def parse_file(path: Path, encoding: str | None = None) -> list[Patient]:
    return parse(read_json(path, encoding))
