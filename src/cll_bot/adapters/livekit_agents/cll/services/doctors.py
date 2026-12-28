"""The lab's doctors, their specialties and branches, from the knowledge base."""

from __future__ import annotations

from typing import Any

from cll_bot.core.models import Candidate, ResolveResult
from cll_bot.core.ports.knowledge import KnowledgeBase

AWAY = {"status": ["On Leave"]}  # doctors whose status holds this are not booked
DOCTOR_FACTS = [
    "doctor_name", "department", "designation", "appointment_type", "fee", "timing", "days", "status",
    "area", "address",
]  # fmt: skip


class Doctors:
    knowledge: KnowledgeBase

    async def specialties(self, *, all_of_them: bool = False) -> list[str]:
        """The specialties with a doctor free now; with `all_of_them`, also those whose doctors are all on
        leave (the caller is then told so, not left asked again)."""
        unless = {} if all_of_them else AWAY
        return [found.name for found in await self.knowledge.find("specialty", {}, unless=unless)]

    async def find_doctor(self, text: str) -> ResolveResult:
        return await self.knowledge.resolve("doctor", text)

    async def find_specialty(self, text: str) -> ResolveResult:
        return await self.knowledge.resolve("specialty", text)

    async def branches(self, specialty: str) -> list[str]:
        found = await self.knowledge.find("doctor_branch", {"department": specialty}, unless=AWAY)
        return [branch.name for branch in found]

    async def doctors(self, specialty: str, branch: str) -> list[Candidate]:
        where = {"department": specialty, "area": branch}
        return await self.knowledge.find("doctor", where, unless=AWAY)

    async def doctor_facts(self, doctor_id: str) -> dict[str, Any]:
        return await self.knowledge.facts("doctor", doctor_id, DOCTOR_FACTS)
