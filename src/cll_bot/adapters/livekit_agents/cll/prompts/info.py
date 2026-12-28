"""Wording for questions about a test (cll/info.py): the lab's own text, never the model's knowledge.

The 4B model explained RBC and CBC from its own knowledge, in made-up Urdu ("رڈ بلیٹس"), with no tool
to ask (2026-11-26); the test list has the lab's own text. With the tool, it still said fasting is needed
for a lipid profile (the list says not) until fasting was named in the tool's description; and it sent
"RBC test", which the word "test" drags to wrong names.
"""

from __future__ import annotations

from typing import Any

from cll_bot.adapters.livekit_agents.cll.prompts import common

TOOL = "test_info"
ASKED = (
    f"if they ask about a test instead (what it is for, preparation, fasting), call {TOOL}, every time, "
    "also for a test already explained"
)  # 2026-12-01: asked again, the model repeated its earlier answer without the tool
# Asked which CBC, the caller's "complete wala" went to add_tests, as if booking it (2026-11-26)
WHICH = (
    f"When they answer, call {TOOL} with the full name of the test they chose, as listed here: this answers "
    "a question and books nothing."
)  # with only "the test they chose", "complete wala" was sent as "CBC" again


def about_test(name: str, facts: dict[str, Any], again: str | None) -> str:
    """What the LLM may tell about one test, and what to do after: in the middle of a booking, `again`
    (its current question, asked again); otherwise offer to book the test."""
    then = again or "Then ask if they want to book it."
    why = common.given(facts.get("why")).rstrip(". ")
    if not why:
        return (
            f"The lab's list has no description of {name}. Tell the caller the lab's team can explain it; "
            f"do not explain it yourself. {then}"
        )
    # Said both ways: told nothing about fasting, the model made up its own answer (2026-11-26)
    told = [f"{name} is done: {why}"]
    preparation = common.given(facts.get("preparation_needed")).rstrip(". ")
    none = not preparation or preparation.casefold() == "none"
    told.append("no preparation is needed" if none else f"preparation: {preparation}")
    fasting = str(facts.get("is_fasting", "")).strip().casefold() == "true"
    told.append("fasting is needed" if fasting else "no fasting is needed")
    if price := common.rupees(facts.get("rate")):
        told.append(f"price: {price}")
    return (
        f"The lab's own text: {'; '.join(told)}. Answer only what the caller asked, in one short Urdu "
        "sentence of your own from this text, adding nothing from your own knowledge; what it does not tell "
        "(e.g. when the report comes), say plainly you do not have this information, e.g. "
        f"'{common.NOT_KNOWN_URDU}'. {then}"
    )


def wanted_done(test: str, *, adding: bool) -> str:
    """test_info pressed when the caller only named a test, asking nothing (2026-12-11: "mny total rbc ka"):
    they want it done, with add_tests when a booking offers it (`adding`)."""
    tool = "add_tests" if adding else "start_home_sampling"
    return (
        f"The caller named {test} and asked nothing about it: they want it done, not explained. Call {tool} "
        f"with [{test!r}] now; tell nothing about the test."
    )
