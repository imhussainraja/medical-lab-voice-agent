"""A lab-system call that a job can do without: a failure gives a fallback answer, is logged and is told
through `report`, so the screens show a failure apart from an empty answer. Errors and logs never hold
the caller's data."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from cll_bot.core.errors import EndpointError

logger = logging.getLogger(__name__)
T = TypeVar("T")

Report = Callable[..., None]  # report(what=, reason=, retrying=, ...): a lab-system call failed


def unreported(**failure: Any) -> None:
    """No call to tell (the shared services)."""


class Reporting:
    report: Report

    async def _optional(
        self, call: Callable[[], Awaitable[T]], fallback: T, what: str, tries: int = 1, **details: Any
    ) -> T:
        """The call's answer; `fallback` when it fails `tries` times. Each failure is logged and reported,
        with `details` (e.g. a booking kept for the team) told to the call's listeners only."""
        for attempt in range(1, tries + 1):
            try:
                return await call()
            except EndpointError as e:  # its message names the path template, not the caller's data
                retrying = attempt < tries
                logger.warning(
                    "lab system failed", extra={"what": what, "reason": str(e), "retrying": retrying}
                )
                self.report(what=what, reason=str(e), retrying=retrying, **details)
        return fallback
