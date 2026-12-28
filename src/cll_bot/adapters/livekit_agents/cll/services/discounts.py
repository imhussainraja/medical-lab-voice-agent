"""CLL's discount cards (the user, 2026-12-01: left open; CLL has not given the list yet, so every card
gives the standard fee)."""

from __future__ import annotations

from collections.abc import Mapping

# The card's name, as callers say it, in lower case -> percent off the tests' total
DISCOUNT_CARDS: Mapping[str, int] = {}
NO_CARD = {"", "none", "no", "nahi", "nahin", "no card"}  # what the tool is given when there is no card


class Discounts:
    def discount(self, card: str) -> int | None:
        """The card's percent off; 0 for no card; None for a card not on the list."""
        said = " ".join(card.casefold().split())
        if said in NO_CARD:
            return 0
        return DISCOUNT_CARDS.get(said)
