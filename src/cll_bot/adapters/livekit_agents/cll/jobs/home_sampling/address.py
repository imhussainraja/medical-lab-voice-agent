"""The address of the visit: one saved on the booking's number, or a new one followed by a landmark near
the house, and then saved with it on the number (the user, 2026-12-03)."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum lists of the tools built below are local variables.

from typing import Annotated

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs import shared
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import NEW_ADDRESS, NONE
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.form_agent import Step
from cll_bot.core.models import PatientAddress


class AddressSteps(Job):
    async def _addresses(self) -> list[PatientAddress]:
        number = shared.booking_number(self)
        return await self.agent.cached(f"addresses:{number}", lambda: self.services.saved_addresses(number))

    async def _address(self) -> PatientAddress | None:
        """The booking's address as saved on the number (with its map position), if it is."""
        chosen = self.form["address"]["id"]
        return next((address for address in await self._addresses() if address.id == chosen), None)

    async def _address_step(self) -> Step:
        saved = await self._addresses()
        new = self._new_address_tool()
        if not saved:
            return Step(
                "Ask for the full address for the sample collection: house number, street, area and city. "
                f"{common.example(wording.ASK_NEW_ADDRESS)} When the caller says an address, call "
                "record_new_address with it at once.",
                (new,),
            )
        texts = [address.address or "" for address in saved]
        return Step(
            f"Saved addresses on the booking's number: {'; '.join(texts)}. Ask whether to collect at one of "
            f"them or at another address. {common.example(wording.ask_saved_address(texts))}",
            (self._saved_address_tool(saved), new),
        )

    def _saved_address_tool(self, saved: list[PatientAddress]) -> FunctionTool:
        by_text = {address.address or "": address for address in saved}

        @function_tool()
        async def choose_saved_address(
            address: Annotated[str, enum_of(list(by_text), "The saved address the caller chose")],
        ) -> str:
            """Call with the saved address the caller chose for the sample collection."""
            if stale := self.agent.stale("choose_saved_address"):
                return stale
            if address not in by_text:
                return f"Ask which address: one of {'; '.join(by_text)}, or a new one."
            # 2026-12-11: "jo apky pass save h" with two saved: the caller's words must pick it
            if not heard.chose(self.agent.heard_since_asked(), address, list(by_text)):
                return (
                    "The caller has not said which saved address, so none is taken; never say one is. "
                    f"{self.agent.again()}"
                )
            saved = by_text[address]
            chosen = {"id": saved.id, "text": address}
            if saved.landmark:  # given with it when the bot added it (the user, 2026-12-03)
                chosen["landmark"] = saved.landmark
            self.agent.remember("address", chosen, private=address)
            return await self.agent.next_step()

        return choose_saved_address

    def _new_address_tool(self) -> FunctionTool:
        @function_tool()
        async def record_new_address(address: str) -> str:
            """Call with a new address for the sample collection, as the caller said it.

            Call it at once, before you say anything, when the caller says an address in any words, e.g.
            "45 B block Model Town Lahore" or "ghar number 12, gali 3, Johar Town". The address is noted
            only by this tool: never say it is saved or noted without it.

            Call it only with an address the caller has just said in their reply. If they only say they
            want to give a new or different address, do not call this tool: ask for the address. Never
            use an address said earlier in the call or a saved address.

            Args:
                address (str): House number, street, area and city
            """
            if stale := self.agent.stale("record_new_address"):
                return stale
            text = address.strip()
            if len(text) < 5:
                return "Ask for the full address: house number, street, area and city."
            # 2026-12-01: told "kal", the model sent A Mall, an address from earlier in the call; 2026-12-11:
            # asked "kya apky pass mera johar town wala pta nh h?", the 4B model noted "Johar Town"
            lines = self.agent.heard_since_asked()
            if heard.asks_about(lines[-1:]):
                return (
                    "The caller asked a question; they gave no address, so nothing is noted; never say it "
                    "is. Answer it from what the tools told (only the saved addresses named are known). "
                    f"{self.agent.again()}"
                )
            if not heard.mentions(lines, text):
                return (
                    "The caller has not said this address since it was asked, so nothing is noted. Ask for "
                    "the address: house number, street, area and city."
                )
            # saved on the number with its landmark, asked next (the user, 2026-12-03)
            self.agent.remember("address", {"id": None, "text": text, NEW_ADDRESS: True}, private=text)
            return await self.agent.next_step()

        return record_new_address

    def _landmark_step(self) -> Step:
        return Step(
            "Ask for a landmark near the house at the new address, so the lab's staff find it easily. "
            f"{common.example(wording.ASK_LANDMARK)} Whatever they answer, call record_landmark: with the "
            "landmark, or with 'none' when they have none.",
            (self._landmark_tool(),),
        )

    def _landmark_tool(self) -> FunctionTool:
        @function_tool()
        async def record_landmark(landmark: str) -> str:
            """Call with the landmark near the house the caller gave for the new address, as they said it
            (in any words or spelling), or with "none" when they have none.

            Args:
                landmark (str): The landmark near the house, or "none"
            """
            if stale := self.agent.stale("record_landmark"):
                return stale
            said = landmark.strip()
            near = None if said.casefold() in NONE else said
            text = self.form["address"]["text"]
            added = await self.services.add_address(shared.booking_number(self), text, near)
            if added is not None:
                (await self._addresses()).append(added)  # offered as saved for the rest of the call
            if near:
                self.state.told.append(near)
            address = {"id": added.id if added else None, "text": text, "landmark": near}
            self.agent.remember("address", address, private=text)
            return await self.agent.next_step()

        return record_landmark
