from typing import Any, Protocol


class BusinessApi(Protocol):
    """Lab systems: bookings, reschedule, cancel, results status.

    Workflows call tools by the name declared in their manifest.
    """

    async def invoke(self, tool: str, payload: dict[str, Any]) -> dict[str, Any]: ...
