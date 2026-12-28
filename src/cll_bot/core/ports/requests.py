from typing import Any, Protocol

from cll_bot.core.models import StoredRequest


class RequestStore(Protocol):
    """Keeps what a workflow submits (a booking, a callback) for the lab's team, until a lab system
    API takes the request directly. Holds patient data: callers' names, numbers and addresses.

    Each failure is an EndpointError whose message holds no data of the request.
    """

    async def save(self, workflow: str, call_id: str, data: dict[str, Any]) -> str:
        """Store one request and return its reference, short enough to read out to the caller."""
        ...

    async def find_open(self, workflow: str, phone: str) -> list[StoredRequest]:
        """The workflow's open requests whose data has this `phone`, oldest first."""
        ...

    async def update(self, reference: str, data: dict[str, Any]) -> None:
        """Replace an open request's data; the reference stays."""
        ...

    async def cancel(self, reference: str) -> None:
        """Mark an open request cancelled; it is kept."""
        ...

    async def close(self) -> None: ...
