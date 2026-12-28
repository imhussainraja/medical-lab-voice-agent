from typing import Protocol

from cll_bot.core.models import NewPatient, Patient, PatientAddress


class PatientLookup(Protocol):
    """Finds registered patients and saved addresses by number, and adds new ones."""

    async def find_by_phone(self, phone: str) -> list[Patient]:
        """Return every patient registered with this number; empty when there are none."""
        ...

    async def find_addresses(self, phone: str) -> list[PatientAddress]:
        """Return the addresses saved for this number (e.g. for home sampling); empty when none."""
        ...

    async def add_patient(self, phone: str, patient: NewPatient) -> Patient:
        """Register a new patient on this number and return it as registered."""
        ...

    async def add_address(self, phone: str, address: str, landmark: str | None = None) -> PatientAddress:
        """Save a new address on this number, with a landmark near it when the caller gave one, and return
        it as saved."""
        ...

    async def close(self) -> None: ...
