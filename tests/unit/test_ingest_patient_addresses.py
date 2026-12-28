from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from cll_bot.ingest._json import JsonFormatError
from cll_bot.ingest.patient_addresses import parse, parse_file

# Fleet's patient address answer (snake_case, coordinates as strings), made-up values.
FLEET_ADDRESS = {
    "id": 501,
    "customer": 9001,
    "longitude": "74.343200",
    "latitude": "31.512600",
    "address": "House 1, Street 2, Lahore",
    "verified": True,
    "verified_at": None,
    "is_valid": True,
    "created": "2026-07-06T09:44:17.469082Z",
    "modified": "2026-07-08T11:26:04.386419Z",
    "google_address": "House 1, Street 2, Lahore ",
    "google_latitude": "31.512600",
    "google_longitude": "74.343200",
}


def test_values_are_kept_exactly_as_delivered_with_their_number():
    (address,) = parse({"03000000000": [FLEET_ADDRESS]})

    assert (address.mobile, address.id, address.customer) == ("03000000000", 501, 9001)
    assert address.address == "House 1, Street 2, Lahore"
    assert str(address.latitude) == "31.512600" and address.longitude == Decimal("74.343200")
    assert (address.verified, address.verified_at, address.is_valid) == (True, None, True)
    assert address.created == datetime(2026, 7, 6, 9, 44, 17, 469082, tzinfo=UTC)
    assert address.google_address == "House 1, Street 2, Lahore "


def test_several_numbers_and_addresses(tmp_path: Path):
    path = tmp_path / "patient_addresses.json"
    data = {"03000000000": [FLEET_ADDRESS, {"id": 502, "address": "Office"}], "03111111111": []}
    path.write_text(json.dumps(data), "utf-8")

    assert [(a.mobile, a.id) for a in parse_file(path)] == [("03000000000", 501), ("03000000000", 502)]


def test_keys_fleet_may_leave_out_are_none():
    (address,) = parse({"03000000000": [{"id": 1, "address": "Office"}]})

    assert address.latitude is None and address.customer is None


@pytest.mark.parametrize("number", ["923000000000", "0300-0000000", "2000"])
def test_rejects_a_number_not_in_local_mobile_form(number: str):
    with pytest.raises(JsonFormatError, match="local form") as error:
        parse({number: [FLEET_ADDRESS]})
    assert number not in str(error.value)


def test_rejects_unknown_key():
    with pytest.raises(JsonFormatError, match="unknown keys \\['city'\\]"):
        parse({"03000000000": [FLEET_ADDRESS | {"city": "Lahore"}]})


def test_rejects_bad_value_without_showing_it():
    with pytest.raises(JsonFormatError, match=r"0\.latitude") as error:
        parse({"03000000000": [FLEET_ADDRESS | {"latitude": "north of Lahore"}]})
    assert "north" not in str(error.value)


@pytest.mark.parametrize("data", [[FLEET_ADDRESS], {"03000000000": FLEET_ADDRESS}])
def test_rejects_other_shapes(data: object):
    with pytest.raises(JsonFormatError):
        parse(data)
