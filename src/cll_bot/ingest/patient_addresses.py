"""Parse a JSON file of saved addresses in the form Fleet's patient address service returns.

Fleet's answer (/Comunication/patientaddress/?mobile=...) is a list of addresses without the
number they belong to, so the file maps each mobile number (local form, "03009999999") to that
list, as delivered:

    {"03009999999": [{"id": 501, "address": "...", "latitude": "31.512600", ...}]}

Keys are Fleet's snake_case field names; every key must be a known one, so nothing is dropped
unseen. Values are kept exactly as written; coordinates keep their digits ("31.512600").
"""

from __future__ import annotations

from dataclasses import fields
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from cll_bot.core.models import PatientAddress, SavedAddress
from cll_bot.core.phone import is_mobile, to_local_number
from cll_bot.ingest._json import JsonFormatError, check_keys, objects, read_json, validate

ADDRESS_FIELDS = tuple(f.name for f in fields(PatientAddress))

_ADDRESSES = TypeAdapter(list[SavedAddress])


def parse(data: Any) -> list[SavedAddress]:
    if not isinstance(data, dict):
        raise JsonFormatError("expected a JSON object of mobile number -> list of addresses")
    rows = []
    for number, (mobile, addresses) in enumerate(data.items(), start=1):
        if not is_mobile(mobile) or to_local_number(mobile) != mobile:
            raise JsonFormatError(f"number {number}: not a mobile number in local form (03XXXXXXXXX)")
        for position, item in enumerate(objects(addresses, "address"), start=1):
            check_keys(item, ADDRESS_FIELDS, f"number {number}, address {position}")
            rows.append({**item, "mobile": mobile})
    return validate(_ADDRESSES, rows)


def parse_file(path: Path, encoding: str | None = None) -> list[SavedAddress]:
    return parse(read_json(path, encoding))
