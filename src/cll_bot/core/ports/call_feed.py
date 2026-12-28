from collections.abc import AsyncIterator, Mapping
from typing import Any, Protocol


class CallFeed(Protocol):
    """Shows calls as they happen, on the live call screen.

    The conversation tells it every event of a call, as it tells the call log, and it hands each one at
    once to whoever subscribes, from any process (the voice worker publishes, the screen listens).
    Events hold what callers say and are not masked, so the feed stays on this machine and keeps
    nothing: a subscriber gets only what happens while it listens.
    """

    def record(self, call_id: str, event: str, details: Mapping[str, Any]) -> None:
        """Publish one event; never blocks or fails the call."""
        ...

    def subscribe(self) -> AsyncIterator[dict[str, Any]]:
        """Every published event as {"call_id", "event", "at", **details}, until the caller stops.

        Raises EndpointError when the feed cannot be reached.
        """
        ...

    async def close(self) -> None: ...
