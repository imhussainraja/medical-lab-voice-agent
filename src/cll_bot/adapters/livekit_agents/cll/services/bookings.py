"""Home sampling bookings and doctor appointments kept for the team in the request store (until a lab
booking API exists): saved, found on a number, changed and cancelled (the user, 2026-12-01)."""

from __future__ import annotations

from typing import Any

from cll_bot.adapters.livekit_agents.cll.services._reporting import Reporting
from cll_bot.core.models import StoredRequest
from cll_bot.core.ports.requests import RequestStore


class Bookings(Reporting):
    requests: RequestStore

    async def save(self, job: str, call_id: str | None, data: dict[str, Any]) -> str | None:
        """The new booking's reference; None when it cannot be saved: it is then reported with the
        booking, which the call log keeps for the team."""
        return await self._optional(
            lambda: self.requests.save(job, call_id or "", data), None, "saving the booking", kept=data
        )

    async def bookings_on(self, job: str, number: str) -> list[StoredRequest]:
        """The open bookings on the number, oldest first; none when the store fails."""
        return await self._optional(
            lambda: self.requests.find_open(job, number), [], "bookings on the number"
        )

    async def update(self, reference: str, data: dict[str, Any]) -> bool:
        """Whether the booking was changed; a failure is reported with the change, kept for the team."""
        return await self._optional(
            lambda: _done(self.requests.update(reference, data)), False, "changing the booking", kept=data
        )

    async def cancel(self, reference: str) -> bool:
        """Whether the booking was cancelled; a failure is reported with its reference."""
        return await self._optional(
            lambda: _done(self.requests.cancel(reference)),
            False,
            "cancelling the booking",
            kept={"reference": reference},
        )


async def _done(change: Any) -> bool:
    await change
    return True
