from datetime import date
from typing import Protocol

from cll_bot.core.models import PatientAddress, TimeSlot


class HomeSampling(Protocol):
    """Home sample collection: when a phlebotomist can visit an address."""

    async def time_slots(self, address: PatientAddress, day: date) -> list[TimeSlot]:
        """Return the open visit times at this address on this day; empty when none are left.

        The address must have a map position (latitude and longitude), else ValueError.
        """
        ...

    async def close(self) -> None: ...
