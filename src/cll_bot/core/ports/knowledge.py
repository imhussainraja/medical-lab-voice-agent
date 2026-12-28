from collections.abc import Collection, Mapping
from typing import Any, Protocol

from cll_bot.core.models import Candidate, ResolveResult


class KnowledgeBase(Protocol):
    """Structured lab data the bot may speak from (plan 7.5).

    Entities are the kinds of item the adapter has data for ("test", "doctor", "specialty").
    """

    async def resolve(self, entity: str, text: str) -> ResolveResult:
        """Match what the caller said to stored items; see cll_bot.core.resolve for the decision rules."""
        ...

    async def facts(self, entity: str, id: str, fields: list[str]) -> dict[str, Any]:
        """Return only the requested fields of one item, as stored; empty when the id is unknown."""
        ...

    async def find(
        self, entity: str, where: Mapping[str, str], unless: Mapping[str, Collection[str]] | None = None
    ) -> list[Candidate]:
        """Every distinct item whose fields equal the given values exactly, by name (score 1); with no
        `where`, every item.

        Rows whose `unless` fields hold one of the given values (any case, outer spaces ignored),
        such as doctors on leave, are left out.
        """
        ...

    async def close(self) -> None: ...
