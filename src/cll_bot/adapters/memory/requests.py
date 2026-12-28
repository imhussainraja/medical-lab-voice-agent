"""The request store in memory (ADAPTER_REQUESTS=memory): nothing reaches the lab's team. For tests and
for scripts/eval_bot.py, whose test calls must not leave bookings in Postgres (2026-12-10: a test run's
booking, kept when its call ended after the caller's yes, showed up as an open booking in the next runs).

It starts empty, or with the seed file's booking groups named in MEMORY_BOOKINGS (comma-separated; the seed
is memory/patients.py's MEMORY_SEED). A booking's `day` may be "+N" or "-N" days from today, so a seeded
booking stays open (or past) whenever the run is; `time` "+Nh" is N hours from now; `status` may say
"cancelled".
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from typing import Any, Self

from cll_bot.adapters.memory.patients import load_seed
from cll_bot.core.models import RequestStatus, StoredRequest

FIRST_REFERENCE = 1042
BOOKINGS = "MEMORY_BOOKINGS"


class MemoryRequestStore:
    """References count from FIRST_REFERENCE; `saved` lists each save as (workflow, call_id, data)."""

    def __init__(self, seeded: list[tuple[str, StoredRequest]] | None = None) -> None:
        self.saved: list[tuple[str, str, dict[str, Any]]] = []
        # reference -> (workflow, the request)
        self.kept: dict[str, tuple[str, StoredRequest]] = {
            request.reference: (workflow, request) for workflow, request in seeded or []
        }

    @classmethod
    def from_env(cls) -> Self:
        groups = [name.strip() for name in os.getenv(BOOKINGS, "").split(",") if name.strip()]
        if not groups:
            return cls()
        seed = load_seed().get("bookings") or {}
        return cls([_seeded(row) for group in groups for row in seed[group]])

    async def save(self, workflow: str, call_id: str, data: dict[str, Any]) -> str:
        data = json.loads(json.dumps(data))  # as Postgres would give it back
        self.saved.append((workflow, call_id, data))
        reference = str(FIRST_REFERENCE + len(self.kept))
        self.kept[reference] = (workflow, StoredRequest(reference, data))
        return reference

    async def find_open(self, workflow: str, phone: str) -> list[StoredRequest]:
        return [
            request
            for kept, request in self.kept.values()
            if kept == workflow
            and request.data.get("phone") == phone
            and request.status == RequestStatus.OPEN
        ]

    async def update(self, reference: str, data: dict[str, Any]) -> None:
        workflow, _ = self.kept[reference]
        self.kept[reference] = (workflow, StoredRequest(reference, json.loads(json.dumps(data))))

    async def cancel(self, reference: str) -> None:
        workflow, request = self.kept[reference]
        self.kept[reference] = (workflow, StoredRequest(reference, request.data, RequestStatus.CANCELLED))

    async def close(self) -> None:
        pass


def _seeded(row: dict[str, Any]) -> tuple[str, StoredRequest]:
    """A seed file's booking: (workflow, the request). Its day may be "+N" or "-N" days from today, its
    time "+Nh" (today, N hours from now: a visit too soon to change); `status` "cancelled" marks it so."""
    data = json.loads(json.dumps(row["data"]))
    day, time = str(data.get("day", "")), data.get("time")
    if day[:1] in "+-" and day[1:].isdigit():
        data["day"] = (date.today() + timedelta(days=int(day))).isoformat()
    if isinstance(time, str) and time.startswith("+") and time.endswith("h"):
        visit = datetime.now() + timedelta(hours=int(time[1:-1]))
        data["day"] = visit.date().isoformat()
        data["time"] = {"id": 0, "text": f"{visit:%I:%M %p}".lstrip("0")}
    status = RequestStatus(row.get("status", RequestStatus.OPEN))
    return row["workflow"], StoredRequest(str(row["reference"]), data, status)
