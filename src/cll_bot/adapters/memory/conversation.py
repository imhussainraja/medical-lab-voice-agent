"""Stand-in conversation for checking the voice path alone: greets and repeats what the caller said."""

from __future__ import annotations

from cll_bot.core.models import TurnResult

GREETING = "Assalam o Alaikum, Anonymous Lab. Main aap ki kya madad kar sakta hoon?"


class EchoConversation:
    """Implements the Conversation port."""

    @classmethod
    def from_env(cls) -> EchoConversation:
        return cls()

    async def start_call(self, call_id: str, caller_number: str | None) -> TurnResult:
        return TurnResult(reply=GREETING)

    async def handle_turn(self, call_id: str, text: str) -> TurnResult:
        return TurnResult(reply=f"Aap ne kaha: {text}")

    async def end_call(self, call_id: str) -> None:
        return None

    async def close(self) -> None:
        return None
