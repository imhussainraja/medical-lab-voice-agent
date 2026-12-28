"""The lab's tests, from the knowledge base."""

from __future__ import annotations

from typing import Any

from cll_bot.core.models import ResolveResult
from cll_bot.core.ports.knowledge import KnowledgeBase

NOT_AT_HOME = "false"  # the test table's can_add value for tests not collected at home
GENDERS = "test_gender_translation"  # who a test is for: "Male,Female", "Female" or "Male"
TEST_FACTS = ["name", "rate", "is_fasting", "can_add", "report_days", GENDERS]
# What the caller is told about a test: the list's short columns (what_tested and how_used are long
# articles written for UK readers)
TEST_INFO = ["name", "why", "preparation_needed", "is_fasting", "rate"]


class LabTests:
    knowledge: KnowledgeBase

    async def find_test(self, text: str) -> ResolveResult:
        return await self.knowledge.resolve("test", text)

    async def test_facts(self, test_id: str, fields: list[str] = TEST_FACTS) -> dict[str, Any]:
        return await self.knowledge.facts("test", test_id, fields)


def at_home(facts: dict[str, Any]) -> bool:
    """Whether the lab collects the test at home: every can_add value but "false"."""
    return str(facts.get("can_add", "")).strip().casefold() != NOT_AT_HOME


def suits(genders: str, gender: str | None) -> bool:
    """Whether a test is for the patient's gender; any test when the gender or the list is not known."""
    listed = {part.strip().casefold() for part in genders.split(",") if part.strip()}
    return gender is None or not listed or gender in listed
