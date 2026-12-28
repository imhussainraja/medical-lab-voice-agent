"""The tests of the booking: each must be in the test list, collected at home and for the patient's
gender. Tests named with the start tool wait for the tests step; once a test is chosen, add_tests and
remove_test stay on offer."""

# No `from __future__ import annotations`: LiveKit reads the tools' type hints at runtime, and the
# enum lists of the tools built below are local variables.

from typing import Annotated, ClassVar

from livekit.agents import FunctionTool
from livekit.agents.llm import function_tool
from pydantic import Field

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.jobs import shared
from cll_bot.adapters.livekit_agents.cll.jobs.base import Job, enum_of
from cll_bot.adapters.livekit_agents.cll.jobs.home_sampling.answers import TESTS_OPEN
from cll_bot.adapters.livekit_agents.cll.prompts import common
from cll_bot.adapters.livekit_agents.cll.prompts import home_sampling as wording
from cll_bot.adapters.livekit_agents.cll.services import at_home, suits
from cll_bot.adapters.livekit_agents.cll.services.lab_tests import GENDERS
from cll_bot.adapters.livekit_agents.form_agent import Step

# 2026-12-02: told "mny ismy 1 or test add krwana h" with no test named, the model sent the booking's own
# Lipid Profile
ADD_TESTS = (
    "Call with the tests the caller wants done at home, as the caller named them. Call it only with test "
    "names the caller said; never with a test they did not name, nor one already in the booking unless "
    "they named it. If they want to add a test but name none, call it with [] (it asks which)."
)  # 2026-12-10: told not to call it then, at the card step the model pressed apply_discount('none') on
# "ismy 1 or test add kro" (3 of 3); with [] the code asks "which other test" (_take_tests)


class LabTestSteps(Job):
    # What to tell when the caller asks to remove the last test; None: it goes, and the tests are asked again
    last_test: ClassVar[str | None] = None

    def _tests_tool(self) -> FunctionTool:
        @function_tool(description=ADD_TESTS)
        async def add_tests(
            tests: Annotated[list[str], Field(description='The test names, e.g. ["CBC", "lipid profile"]')],
        ) -> str:
            if stale := self.agent.stale("add_tests"):
                return stale
            return await self._take_tests(tests)

        return add_tests

    def _remove_tool(self) -> FunctionTool:
        chosen = [test["name"] for test in self.form["tests"]]

        @function_tool()
        async def remove_test(
            test: Annotated[str, enum_of(chosen, "The test the caller wants taken off the booking")],
        ) -> str:
            """Call when the caller wants one of the booking's tests taken off it."""
            if stale := self.agent.stale("remove_test"):
                return stale
            tests = self.form["tests"]
            if test not in chosen:
                return f"Ask which test to take off: {', '.join(chosen)}."
            if len(tests) == 1 and self.last_test:
                return self.last_test
            self.form["tests"] = [kept for kept in tests if kept["name"] != test]
            self.tests_changed()
            self._tell_tests([test], [])
            return " ".join([f"Removed {test}.", *self._amount_again(), await self.agent.next_step()])

        return remove_test

    async def _keep_tests(self, names: list[str]) -> str:
        """Tests named with the start tool wait for the tests step, after the number, patient and address
        (the design's order)."""
        said = self.form.setdefault("tests_said", [])
        said.extend(name for name in names if name.casefold() not in {kept.casefold() for kept in said})
        return await self.agent.next_step()

    async def _said_tests(self, names: list[str], notes: list[str]) -> Step | None:
        """The tests named with the start tool, at the tests step; a step when one waits for the caller."""
        before, waiting = self._test_ids(), False
        for name in names:
            note, needs_answer = await self._add_test(name)
            notes.append(note)
            waiting = waiting or needs_answer
        if not waiting and (ask := self._open_test()):
            notes.append(ask)
            waiting = True
        if self._test_ids() != before:
            self.tests_changed()
        if not waiting:
            return None
        chosen = self.form.get("tests")  # then add_tests is offered with the job's own tools
        if chosen:  # add_tests is among the job's own tools, so the step has none to name it
            return Step("Wait for the caller's answer, then call add_tests.")
        return Step("Wait for the caller's answer.", (self._tests_tool(),))

    def _before_tests_step(self) -> bool:
        """Whether the tests step is still to come: tests named before it wait for it (the design's order)."""
        return False

    async def _take_tests(self, names: list[str]) -> str:
        if self._before_tests_step():
            if not names:
                ask = common.example(wording.ASK_TEST)
                return f"Ask which test they want; then call add_tests with it. {ask}"
            # 2026-12-11: told "23 saal" at the new patient's question, the 4B model pressed
            # add_tests(['CBC'])
            if unsaid := self._unsaid(names):
                return (
                    f"The caller did not name {', '.join(unsaid)} now, so nothing is added. "
                    f"{self.agent.answer_now()}"
                )
            said = self.form.setdefault("tests_said", [])
            said.extend(name for name in names if name.casefold() not in {kept.casefold() for kept in said})
            return (
                f"{', '.join(names)} is kept for this booking and looked up once the questions before the "
                f"tests are answered; tell the caller briefly. {self.agent.again()}"
            )
        if unsaid := self._unsaid(names):  # 2026-12-14: "khoon ka test" was sent as CBC
            ask = common.example(wording.ASK_TEST)
            return (
                f"{', '.join(unsaid)} is not added: the caller did not name it. Ask which test they mean, "
                f"by its name. {ask} {self.agent.again()}"
            )
        notes, waiting = [], False
        before, had = self._test_ids(), [test["name"] for test in self.form.get("tests", [])]
        left = self.form.pop(TESTS_OPEN, None) if not names else None
        if left:  # asked which, they want none of them
            notes.append(f"None of the tests asked about for {', '.join(left)} is added; tell the caller.")
        for name in names:
            note, needs_answer = await self._add_test(name)
            notes.append(note)
            waiting = waiting or needs_answer
        if not waiting and (ask := self._open_test()):
            notes.append(ask)
            waiting = True
        changed = self._test_ids() != before
        if changed:
            self.tests_changed()
            notes += self._amount_again()
            if had:  # a change to the booking's tests, told back (the user, 2026-12-03)
                self._tell_tests([], [test["name"] for test in self.form["tests"] if test["name"] not in had])
        if waiting:  # the step stays; add_tests takes the answer
            tools = self.agent.job_tools()  # add_tests among them once a test is chosen
            asked = " ".join([*notes, "Wait for the caller's answer, then call add_tests."])
            await self.agent.offer(tools if self.form.get("tests") else (self._tests_tool(), *tools), asked)
            return asked
        if not changed and self.form.get("tests") and not left:
            # Nothing added (already in the booking, or refused): the caller wanted a test added, so ask
            # which; going on to the next step left their wish unanswered (2026-12-02). The step's tools
            # stay, add_tests among them.
            ask = f"ask which other test they want to add. {common.example(wording.ASK_OTHER_TEST)}"
            # add_tests([]): no test named yet, so nothing to tell first
            return " ".join([*notes, f"Tell the caller, and {ask}"]) if notes else ask.capitalize()
        return " ".join([*notes, await self.agent.next_step()])

    async def _add_test(self, name: str) -> tuple[str, bool]:
        """A note on one test the caller named, and whether it waits for the caller's answer."""
        found = await self.services.find_test(name)
        waiting = {said.casefold() for said in self.form.get(TESTS_OPEN, {})}
        if found.candidates and name.casefold() in waiting:
            # 2026-12-11: told "dengue wala" for the CBC asked about, the 4B model sent 'CBC' again: the
            # caller's words pick the option
            options = [candidate.name for candidate in found.candidates]
            if choice := heard.picked(self.agent.heard_since_asked(), options):
                found = await self.services.find_test(choice)
        if question := common.resolve_note(found, "test", name, "add_tests"):
            if found.candidates:  # kept until one of them is chosen
                options = [candidate.name for candidate in found.candidates]
                self.form.setdefault(TESTS_OPEN, {})[name] = {"options": options, "ask": question}
                # Told "dengue wala" for CBC, the model also sent "Total RBC" for the RBC still asked
                # about, a choice the caller never made (2026-12-10)
                question += (
                    " Then call add_tests only with what the caller chose; another test still to choose is "
                    "asked about next."
                )
            return question, True
        test = found.candidates[0]
        # 2026-12-10: told "dengue wala" for the CBC asked about, the model also sent "Total RBC" for the
        # RBC still to be asked about, a choice the caller never made
        if unchosen := self._unchosen(test.name):
            return unchosen, False
        self._chosen(test.name)
        if any(chosen["id"] == test.id for chosen in self.form.get("tests", [])):
            return f"{test.name} is already in the booking.", False
        facts = await self.services.test_facts(test.id)
        if not at_home(facts):
            return f"{test.name} is not collected at home; tell the caller it is done at a lab branch.", False
        gender = await shared.patient_gender(self)
        genders = str(facts.get(GENDERS, ""))
        if not suits(genders, gender):
            told = f"{test.name} is only for {genders} patients; tell the caller it cannot be booked for "
            return f"{told}this {gender} patient.", False
        self.form.setdefault("tests", []).append(
            {"id": test.id, "name": test.name, "rate": facts.get("rate", ""), "genders": genders}
        )
        price = common.rupees(facts.get("rate"))
        fasting = (
            "; fasting is needed" if str(facts.get("is_fasting", "")).strip().casefold() == "true" else ""
        )
        return f"Added {test.name}{f' ({price})' if price else ''}{fasting}.", False

    def _unsaid(self, names: list[str]) -> list[str]:
        """The test names the caller's words do not name; an option of a test asked about is named by
        its choice ("dengue wala"), which _unchosen checks."""
        lines = self.agent.heard_since_asked()
        waiting = self.form.get(TESTS_OPEN, {})
        options = {option for entry in waiting.values() for option in entry["options"]}
        return [
            name
            for name in names
            if name not in options
            and name.casefold() not in {said.casefold() for said in waiting}
            and not heard.names_test(lines, name)
        ]

    def _unchosen(self, name: str) -> str | None:
        """Why the test is not added, when it is one of the options of a test named that waits to be
        chosen and the caller's words since the question do not choose it; None otherwise."""
        lines = self.agent.heard_since_asked()
        for said, entry in self.form.get(TESTS_OPEN, {}).items():
            if name in entry["options"] and not heard.chose(lines, name, entry["options"]):
                return (
                    f"{name} is not added: the caller did not choose it for '{said}', which is still to be "
                    "chosen."
                )
        return None

    def _chosen(self, name: str) -> None:
        """A test was chosen: a name said that it was one of the options of is settled."""
        waiting = self.form.get(TESTS_OPEN, {})
        for said in [said for said, entry in waiting.items() if name in entry["options"]]:
            del waiting[said]
        if not waiting:
            self.form.pop(TESTS_OPEN, None)

    def _open_test(self) -> str | None:
        """The question about the first test named that still waits to be chosen, if any."""
        waiting = self.form.get(TESTS_OPEN)
        if not waiting:
            return None
        said, entry = next(iter(waiting.items()))
        return (
            f"The caller also named '{said}', which is still to be chosen. {entry['ask']} If they want none "
            "of these, call add_tests with []. Wait for the caller's answer, then call add_tests."
        )

    async def _drop_unsuited(self, notes: list[str]) -> None:
        """Takes off the tests that are not for the patient's gender: tests named before the patient was
        known, or the patient changed (the user, 2026-12-01)."""
        tests = self.form.get("tests", [])
        gender = await shared.patient_gender(self)
        unsuited = [test for test in tests if not suits(test.get("genders", ""), gender)]
        if unsuited:
            self.form["tests"] = [test for test in tests if test not in unsuited]
            names = ", ".join(test["name"] for test in unsuited)
            notes.append(f"{names} is not for a {gender} patient, so it is taken off; tell the caller.")
            self.tests_changed()

    def tests_changed(self) -> None:
        """The tests were added to or taken off: the read-back is said again with the new total (the
        design); a new booking keeps its discount card."""
        self.form.pop("confirmed", None)

    def _tell_tests(self, removed: list[str], added: list[str]) -> None:
        """Tell the caller the tests taken off or added and those the booking has now."""
        now = [test["name"] for test in self.form["tests"]]
        did = "; ".join(
            part
            for part in (
                f"{', '.join(removed)} taken off" if removed else "",
                f"{', '.join(added)} added" if added else "",
            )
            if part
        )
        english = f"{did}; the booking now has {', '.join(now)}"
        self.agent.tell_change(english, wording.tests_changed(removed, added, now))

    def _test_ids(self) -> list[str]:
        return [test["id"] for test in self.form.get("tests", [])]
