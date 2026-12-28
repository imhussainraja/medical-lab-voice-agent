from typing import Protocol

from cll_bot.core.models import TurnResult


class Conversation(Protocol):
    """What a voice framework (LiveKit, Pipecat, a text test client) calls: text in, reply out, per call."""

    async def start_call(self, call_id: str, caller_number: str | None) -> TurnResult: ...

    async def handle_turn(self, call_id: str, text: str) -> TurnResult: ...

    async def end_call(self, call_id: str) -> None: ...

    async def close(self) -> None:
        """Release what the conversation holds (connections), after its calls end."""
        ...
