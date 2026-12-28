from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from cll_bot.adapters.fleet.endpoints import (
    PATIENT_ADDRESS,
    SEARCH_PATIENT,
    PatientAddressRequest,
    SearchPatientRequest,
)
from cll_bot.adapters.fleet.http import Endpoint
from cll_bot.adapters.fleet.service import FleetService
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import NewPatient, Patient, PatientAddress
from cll_bot.core.phone import to_local_number

RequestT = TypeVar("RequestT")
ItemT = TypeVar("ItemT")


class FleetPatientLookup(FleetService):
    """Implements the PatientLookup port with Fleet's patient search and saved addresses."""

    async def find_by_phone(self, phone: str) -> list[Patient]:
        return await self._by_phone(SEARCH_PATIENT, SearchPatientRequest, phone)

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        return await self._by_phone(PATIENT_ADDRESS, PatientAddressRequest, phone)

    async def add_patient(self, phone: str, patient: NewPatient) -> Patient:
        raise EndpointError("Fleet: no patient registration API is known yet")

    async def add_address(self, phone: str, address: str, landmark: str | None = None) -> PatientAddress:
        raise EndpointError("Fleet: no API to save an address is known yet")

    async def _by_phone(
        self,
        endpoint: Endpoint[RequestT, list[ItemT]],
        request: Callable[[str], RequestT],
        phone: str,
    ) -> list[ItemT]:
        """Call a by-phone endpoint with the number in local form; no call when there is no number."""
        local = to_local_number(phone)
        if local is None:
            return []
        return await self._client.call(endpoint, request(local))
