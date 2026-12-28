from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal

import httpx
import pytest

from cll_bot.adapters.fleet.config import FleetConfig
from cll_bot.adapters.fleet.home_sampling import FleetHomeSampling
from cll_bot.adapters.fleet.http import Endpoint, FleetClient
from cll_bot.adapters.fleet.patients import FleetPatientLookup
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import PatientAddress, TimeSlot

CONFIG = FleetConfig(
    base_url="https://fleet.test/api/v1",
    reports_base_url="https://reports.test/api/v1",
    token_url="https://auth.test/token",
    auth_url="https://auth.test/authorize",
    client_id="client",
    client_secret="secret",
    bearer_token="test-token",
)

# Dummy record in Fleet's wire format.
PATIENT_JSON = {
    "id": 101,
    "patientNumber": "1001-26-101",
    "firstName": "Test",
    "lastName": "Patient",
    "fhname": "Parent",
    "ageSex": "30 Y(s)/ Male ",
    "nic": "",
    "phone": "03001234567",
    "cardNumber": None,
    "dateRegistered": "2026-08-07T18:27:00",
    "dateOfBirth": "1996-01-02T00:00:00",
    "location": 1001,
    "center": "Head Office",
    "sex": 1,
    "userId": "",
    "email": "",
}

# Dummy address in the address service's wire format (snake_case, coordinates as strings).
ADDRESS_JSON = {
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
    "google_address": "House 1, Street 2, Lahore",
    "google_latitude": "31.512600",
    "google_longitude": "74.343200",
}

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
async def fleet() -> AsyncIterator[Callable[[Handler], FleetClient]]:
    """Build a FleetClient whose requests go to the given handler instead of the network."""
    clients: list[FleetClient] = []

    def build(handler: Handler) -> FleetClient:
        clients.append(FleetClient(CONFIG, CONFIG.base_url, transport=httpx.MockTransport(handler)))
        return clients[-1]

    yield build
    for client in clients:
        await client.close()


async def test_search_by_phone_sends_local_number_and_token(fleet):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[PATIENT_JSON])

    [patient] = await FleetPatientLookup(fleet(handler)).find_by_phone("+92 300 1234567")

    assert seen[0].method == "GET"
    assert seen[0].url == "https://fleet.test/api/v1/services/searchpatient/03001234567"
    assert seen[0].headers["Authorization"] == "Bearer test-token"
    assert (patient.id, patient.patient_number, patient.father_husband_name) == (101, "1001-26-101", "Parent")
    assert patient.date_registered == datetime(2026, 8, 7, 18, 27)
    assert patient.date_of_birth == date(1996, 1, 2)
    assert (patient.card_number, patient.age_sex) == (None, "30 Y(s)/ Male ")


async def test_addresses_by_phone_use_mobile_query_and_snake_case_keys(fleet):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[ADDRESS_JSON])

    [address] = await FleetPatientLookup(fleet(handler)).find_addresses("923001234567")

    assert seen[0].url == "https://fleet.test/api/v1/Comunication/patientaddress/?mobile=03001234567"
    assert (address.id, address.customer, address.address) == (501, 9001, "House 1, Street 2, Lahore")
    assert (address.latitude, address.longitude) == (Decimal("31.512600"), Decimal("74.343200"))
    assert str(address.latitude) == "31.512600"
    assert (address.verified, address.verified_at, address.is_valid) == (True, None, True)
    assert address.created == datetime(2026, 7, 6, 9, 44, 17, 469082, tzinfo=UTC)
    assert address.google_address == "House 1, Street 2, Lahore"


async def test_time_slots_use_the_address_position_and_day(fleet):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200, json=[{"id": 14210, "time": "13:30:00"}, {"id": 14211, "time": "14:00:00"}]
        )

    address = PatientAddress(id=501, latitude=Decimal("31.512600"), longitude=Decimal("74.343200"))

    slots = await FleetHomeSampling(fleet(handler)).time_slots(address, date(2026, 11, 3))

    assert seen[0].url.path == "/api/v1/Comunication/timeslots/"
    assert dict(seen[0].url.params) == {
        "latitude": "31.512600",
        "longitude": "74.343200",
        "dateTime": "2026-11-03",
    }
    assert slots == [TimeSlot(14210, time(13, 30)), TimeSlot(14211, time(14, 0))]


async def test_time_slots_need_a_map_position(fleet):
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    with pytest.raises(ValueError, match="address 501 has no map position"):
        await FleetHomeSampling(fleet(handler)).time_slots(PatientAddress(id=501), date(2026, 11, 3))


async def test_no_patients_is_an_empty_list(fleet):
    lookup = FleetPatientLookup(fleet(lambda _: httpx.Response(200, json=[])))

    assert await lookup.find_by_phone("03001234567") == []


async def test_caller_without_number_is_not_looked_up(fleet):
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    assert await FleetPatientLookup(fleet(handler)).find_by_phone("anonymous") == []


async def test_missing_optional_fields_are_none(fleet):
    sparse = {k: v for k, v in PATIENT_JSON.items() if k not in {"email", "nic", "dateOfBirth"}}

    [patient] = await FleetPatientLookup(fleet(lambda _: httpx.Response(200, json=[sparse]))).find_by_phone(
        "03001234567"
    )

    assert (patient.email, patient.nic, patient.date_of_birth) == (None, None, None)


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(401, text="Token has expired or been revoked"), "HTTP 401: Token has expired"),
        (httpx.Response(200, json={"not": "a list"}), "unexpected response"),
        (httpx.Response(200, json=[{"id": "x"}]), "unexpected response"),
    ],
)
async def test_failures_raise_endpoint_error_without_the_number(fleet, response, message):
    with pytest.raises(EndpointError, match=message) as info:
        await FleetPatientLookup(fleet(lambda _: response)).find_by_phone("03001234567")
    assert "03001234567" not in str(info.value)
    assert "/services/searchpatient/{phone}" in str(info.value)


async def test_network_failure_raises_endpoint_error(fleet):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(EndpointError, match="ConnectTimeout"):
        await FleetPatientLookup(fleet(handler)).find_by_phone("03001234567")


@dataclass(frozen=True)
class BookingRequest:
    patient_id: int
    test_codes: list[str]
    note: str | None = None


@dataclass(frozen=True)
class BookingReply:
    booking_ref: str


async def test_endpoint_puts_other_fields_in_camel_case_body_and_query(fleet):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"bookingRef": "B-1"})

    client = fleet(handler)
    post = Endpoint("POST", "/bookings/{patient_id}", BookingRequest, BookingReply)
    get = Endpoint("GET", "/bookings/{patient_id}", BookingRequest, BookingReply)

    assert await client.call(post, BookingRequest(7, ["1100"])) == BookingReply("B-1")
    await client.call(get, BookingRequest(7, ["1100"], note="a b"))

    assert seen[0].url.path == "/api/v1/bookings/7"
    assert json.loads(seen[0].content) == {"testCodes": ["1100"]}
    assert seen[1].url.params["note"] == "a b"
    assert seen[1].content == b""
