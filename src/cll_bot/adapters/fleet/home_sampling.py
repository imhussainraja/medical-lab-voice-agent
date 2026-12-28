from __future__ import annotations

from datetime import date

from cll_bot.adapters.fleet.endpoints import TIME_SLOTS, TimeSlotsRequest
from cll_bot.adapters.fleet.service import FleetService
from cll_bot.core.models import PatientAddress, TimeSlot


class FleetHomeSampling(FleetService):
    """Implements the HomeSampling port with Fleet's time slots."""

    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        if address.latitude is None or address.longitude is None:
            raise ValueError(f"address {address.id} has no map position")
        return await self._client.call(
            TIME_SLOTS,
            TimeSlotsRequest(latitude=address.latitude, longitude=address.longitude, date_time=day),
        )
