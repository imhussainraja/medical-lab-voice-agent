"""The standard fee of the tests, the discount card, and the amount to pay."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime.

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.cll.services.discounts import DISCOUNT_CARDS
from cll_bot.adapters.livekit_agents.form_agent import Step


class AmountSteps(Job):
    def _card_step(self) -> Step:
        tests, total = self._tests_total()
        fee = f"{total} rupees" if total is not None else "at the lab's rates"
        return Step(
            f"The standard fee for {tests} is {fee}. Tell the caller, and ask whether they have an Anonymous "
            f"Lab discount card. {common.example(wording.ask_card(total))} Whatever they answer about the "
            "card, call apply_discount: with the card, or with 'none' when they have no card. If they want "
            "another test, call add_tests (with [] when they name none); a question about the booking goes "
            f"to request_so_far. Neither is an answer about the card. {self._cards_known()}",
            (self._card_tool(),),
        )  # 2026-12-01: told "nh mere pass koi nh h", the model pressed nothing (3 of 3); "no card" only
        # in the tool's description was not enough. 2026-12-10: "whatever they answer" made it press
        # apply_discount('none') on "ab mere kitny test add h" and "ismy 1 or test add kro" (3 of 3 each)

    @staticmethod
    def _cards_known() -> str:
        """What may be told about the lab's cards: their names, or that it is not known (CLL has not given
        the list yet); asked which cards there are, the model made one up (2026-12-10)."""
        if DISCOUNT_CARDS:
            return f"The lab's discount cards are: {', '.join(DISCOUNT_CARDS)}; tell nothing else about them."
        return (
            "Which cards the lab has is not known here: if they ask, say you do not have this information, "
            f"e.g. '{common.NOT_KNOWN_URDU}', and ask about the card again."
        )

    def _card_tool(self) -> FunctionTool:
        @function_tool()
        async def apply_discount(card: str) -> str:
            """Call as soon as the caller answers whether they have a discount card, in any words or
            spelling: with the card's name or number as they said it, or with "none" when they say in any
            way that they have no card.

            Args:
                card (str): The card's name or number, or "none"
            """
            if stale := self.agent.stale("apply_discount"):
                return stale
            # 2026-12-10: told "ismy 1 or test add kro" at this step, both models pressed it with 'none'
            lines = self.agent.heard_since_asked()
            if self.services.discount(card) == 0 and not heard.says_no(lines):
                return (
                    "The caller has not said whether they have a card, so nothing is kept. If they want "
                    "another test, call add_tests (with [] when they name none); answer a question with its "
                    f"tool. {self.agent.answer_now()}"
                )
            percent = self.services.discount(card)
            self.agent.remember("card", {"card": card.strip() if percent else None, "percent": percent or 0})
            if percent is None:  # told first, in its own Urdu: the amount's example alone was said
                amount = self._payable()
                urdu = wording.card_unknown(card.strip()) + (
                    f" {wording.payable(amount)}" if amount is not None else ""
                )
                told = [
                    f"'{card}' is not a discount card of the lab: the standard fee applies. First tell the "
                    f"caller this, then the amount to pay ({amount} rupees). {common.example(urdu)}"
                ]
                return " ".join([*told, await self.agent.next_step()])
            return " ".join([*self._amount(), await self.agent.next_step()])

        return apply_discount

    def _amount(self) -> list[str]:
        """The amount to pay, worked out here, as a note for the LLM to tell."""
        amount = self._payable()
        if amount is None:
            return ["The team will confirm the amount to pay; tell the caller."]
        return [f"The amount to pay is {amount} rupees; tell them. {common.example(wording.payable(amount))}"]

    def _amount_again(self) -> list[str]:
        """After the tests changed: the new amount, when the card was already asked."""
        return self._amount() if "card" in self.form and self.form.get("tests") else []

    def _payable(self) -> int | None:
        """The tests' total less the card's discount; None when a rate is not a number."""
        total = self._tests_total()[1]
        percent = self.form.get("card", {}).get("percent", 0)
        return None if total is None else round(total * (100 - percent) / 100)

    def _tests_total(self) -> tuple[str, int | None]:
        """The chosen tests' names and their standard total in rupees (None when a rate is not a number)."""
        tests = self.form["tests"]
        rates = [common.amount(test["rate"]) for test in tests]
        total = sum(rate for rate in rates if rate is not None) if None not in rates else None
        return ", ".join(test["name"] for test in tests), total
