from datetime import date
from typing import Protocol

from cll_bot.core.models import Passage


class Retriever(Protocol):
    """RAG over approved documents. Returns ranked passages; the caller applies the thresholds."""

    async def search(
        self,
        query: str,
        *,
        entity: str | None = None,
        on_date: date | None = None,
        limit: int = 3,
    ) -> list[Passage]: ...
