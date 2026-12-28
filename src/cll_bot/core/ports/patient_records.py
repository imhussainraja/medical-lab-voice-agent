from typing import Protocol

from cll_bot.core.models import Patient, SavedAddress


class PatientWriter(Protocol):
    """Stores a parsed patient list. Replaces the whole previously loaded list."""

    async def replace(self, patients: list[Patient]) -> None: ...

    async def close(self) -> None: ...


class PatientAddressWriter(Protocol):
    """Stores parsed saved addresses with their numbers. Replaces the whole previously loaded list."""

    async def replace(self, addresses: list[SavedAddress]) -> None: ...

    async def close(self) -> None: ...
