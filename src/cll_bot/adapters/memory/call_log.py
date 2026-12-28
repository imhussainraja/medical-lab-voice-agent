"""CallLog kept in memory, for tests and for runs that should leave no files."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self


class MemoryCallLog:
    """Implements the CallLog port: every event as (call_id, event, details), unmasked."""

    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict[str, Any]]] = []

    @classmethod
    def from_env(cls) -> Self:
        return cls()

    def record(self, call_id: str, event: str, details: Mapping[str, Any]) -> None:
        self.events.append((call_id, event, dict(details)))

    async def close(self) -> None:
        pass
