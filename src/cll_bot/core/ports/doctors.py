from typing import Protocol

from cll_bot.core.models import Doctor


class DoctorWriter(Protocol):
    """Stores a parsed doctor list. Replaces the whole previously loaded list."""

    async def replace(self, doctors: list[Doctor]) -> None: ...

    async def close(self) -> None: ...
