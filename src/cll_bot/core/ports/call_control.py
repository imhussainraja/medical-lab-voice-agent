from typing import Protocol


class CallControl(Protocol):
    """Telephony actions, carried out for a conversation's control events (transfer, hangup)."""

    async def transfer(self, call_id: str, target: str) -> None: ...

    async def hangup(self, call_id: str) -> None: ...
