from typing import Protocol

from cll_bot.core.models import LabTest


class LabTestWriter(Protocol):
    """Stores a parsed test list. Replaces the whole previously loaded list."""

    async def replace(self, tests: list[LabTest]) -> None: ...

    async def close(self) -> None: ...
