from typing import Protocol


class SmsSender(Protocol):
    async def send(self, phone: str, text: str) -> None: ...
