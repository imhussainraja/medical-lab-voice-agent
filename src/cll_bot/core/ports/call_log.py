from collections.abc import Mapping
from typing import Any, Protocol


class CallLog(Protocol):
    """Keeps what happens in each call (plan 9 and E13), so failures can be replayed.

    The conversation tells it every event of a call, from "start" to "end". The details name the values
    that are personal data under "private"; a log masks them unless told not to.
    """

    def record(self, call_id: str, event: str, details: Mapping[str, Any]) -> None: ...

    async def close(self) -> None: ...
