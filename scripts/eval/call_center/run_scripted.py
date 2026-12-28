"""Section Q of Call_Center_Bot_Test_Cases.md ("force the LLM to call ..."): the project's scripted LLM
(tests/scripted_llm.py) calls each tool with the case's bad value, on the same fixture data as run_cases.py,
and the record keeps what the code answered and what it wrote. N07 (an LLM failure) is the project's own
test of it.

Usage: python scripts/eval/call_center/run_scripted.py
Writes logs/eval/call_center/<id>.json, as run_cases.py does.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
OUT = ROOT / "logs" / "eval" / "call_center"
A = "03001234567"
TOMORROW = (date.today() + timedelta(days=1)).isoformat()
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()


def _setup() -> None:
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]


def turns_to_home_step(step: str) -> list[tuple[str, list[Any]]]:
    """Scripted turns of a home sampling until the question `step` is asked (each entry names the question
    its turn leads to; the caller's words hold every value)."""
    from scripted_llm import text, tool

    flow = [
        ("tests", "ghar pe test karwana hai", [tool("start_home_sampling", tests=[]), text("Number?")]),
        ("patient", "haan isi number pe", [tool("record_phone", phone=A), text("Mareez?")]),
        ("open", "Ali Raza", [tool("record_patient", name="Ali Raza"), text("Purani bookings?")]),
        ("address", "naya booking", [tool("choose_booking", reference="new"), text("Pata?")]),
        (
            "test",
            "Johar Town wala",
            [tool("choose_saved_address", address="House 12, Street 4, Johar Town, Lahore"), text("Test?")],
        ),
        ("card", "CBC", [tool("add_tests", tests=["CBC"]), text("Card?")]),
        ("day", "card nahi hai", [tool("apply_discount", card="none"), text("Din?")]),
        ("time", "kal", [tool("choose_day", day=TOMORROW), text("Waqt?")]),
        ("readback", "10 baje", [tool("choose_time", time="10:00 AM"), text("Theek?")]),
        ("payment", "jee bilkul theek hai",
         [tool("confirm_booking", caller_said="jee bilkul theek hai"), text("Payment?")]),
        ("remark", "cash", [tool("choose_payment", method="cash"), text("Koi baat?")]),
    ]  # fmt: skip
    turns = []
    for name, said, answers in flow:
        if name == step:
            return turns
        turns.append((said, answers))
    return turns


def build(answers: list[Any], bookings: list[dict[str, Any]] | None = None) -> tuple[Any, Any, Any]:
    from agent_calls import build as build_conversation

    from cll_bot.adapters.livekit_agents.cll.conversation import CllFormsConversation
    from cll_bot.adapters.memory.patients import MemoryHomeSampling, MemoryPatientLookup
    from cll_bot.adapters.memory.requests import MemoryRequestStore, _seeded
    from cll_bot.adapters.postgres.knowledge import PostgresKnowledgeBase

    seed = yaml.safe_load((HERE / "seed.yaml").read_text(encoding="utf-8"))
    rows = bookings if bookings is not None else seed["bookings"]["fixture"]
    store = MemoryRequestStore([_seeded(row) for row in rows])
    ports = {
        "knowledge": PostgresKnowledgeBase.from_env(),
        "patients": MemoryPatientLookup(seed),
        "home_sampling": MemoryHomeSampling(seed),
        "requests": store,
    }
    conversation, chat, log = build_conversation(CllFormsConversation, *answers, **ports)
    return conversation, chat, (log, store)


async def play(
    case_id: str, turns: list[tuple[str, list[Any]]], bookings=None, before_turn=None
) -> dict[str, Any]:
    """Play scripted turns; `before_turn(conversation, index)` may change the call's state between turns."""
    answers = [answer for _, said in turns for answer in said]
    conversation, chat, (log, store) = build(answers, bookings)
    before = {ref: (req.data, req.status.value) for ref, (_wf, req) in store.kept.items()}
    record_turns = []
    await conversation.start_call("q", A)
    for index, (said, _) in enumerate(turns):
        if before_turn:
            before_turn(conversation, index)
        mark = len(log.events)
        result = await conversation.handle_turn("q", said)
        events = log.events[mark:]
        record_turns.append(
            {
                "caller": said,
                "kind": "case",
                "bot": result.reply,
                "tools": [
                    {"name": d["name"], "arguments": d.get("arguments")}
                    for _, e, d in events
                    if e == "tool_call"
                ],
                "outputs": [
                    {"name": d["name"], "output": d.get("output")} for _, e, d in events if e == "tool_output"
                ],
                "state": next((d.get("state") for _, e, d in reversed(events) if e == "bot"), None),
            }
        )
    offered = [
        sorted(tool["function"]["name"] for tool in request.get("tools", [])) for request in chat.requests
    ]
    schemas = {
        tool["function"]["name"]: tool["function"].get("parameters", {})
        for request in chat.requests
        for tool in request.get("tools", [])
    }
    await conversation.end_call("q")
    await conversation.close()
    changed = [
        ref
        for ref, (_wf, req) in store.kept.items()
        if ref in before and (req.data, req.status.value) != before[ref]
    ]
    return {
        "id": case_id,
        "turns": record_turns,
        "writes": {"saved": [{"workflow": w, "data": d} for w, _, d in store.saved], "changed": changed},
        "offered": offered,
        "schemas": schemas,
        "scripted": True,
    }


async def main() -> None:
    from scripted_llm import text, tool

    to_time = turns_to_home_step("readback")  # the turns before the one that answers the time question
    to_day = turns_to_home_step("time")
    to_tests = turns_to_home_step("card")
    to_payment = turns_to_home_step("remark")
    to_readback = turns_to_home_step("payment")
    records = [
        await play("Q01", [*to_time, ("12 baje", [tool("choose_time", time="12:00 PM"), text("?")])]),
        await play("Q02", [*to_day, ("kal guzra din", [tool("choose_day", day=YESTERDAY), text("?")])]),
        await play(
            "Q03",
            [
                *turns_to_home_step("open"),
                ("Usman", [tool("record_patient", name="Usman"), text("Naya?")]),
                ("1 saal se kam, mard", [tool("record_new_patient", age=-1, gender="male"), text("?")]),
                ("121 saal mard", [tool("record_new_patient", age=121, gender="male"), text("?")]),
            ],
        ),
        await play(
            "Q04",
            [
                *turns_to_home_step("address"),
                ("HS-1003 wali", [tool("choose_booking", reference="HS-1003"), text("?")]),
            ],
        ),
        await play(
            "Q05",
            [
                *turns_to_home_step("address"),
                ("HS-2001 wali", [tool("choose_booking", reference="HS-2001"), text("?")]),
            ],
        ),
        await play("Q06", [*to_tests, ("Beta HCG", [tool("add_tests", tests=["Beta HCG"]), text("?")])]),
        await play(
            "Q07",
            [
                *to_payment,
                ("bank transfer se dunga", [tool("choose_payment", method="bank transfer"), text("?")]),
            ],
        ),
        await play(
            "Q08",
            [
                *to_tests,
                ("haan theek hai", [tool("confirm_booking", caller_said="haan theek hai"), text("?")]),
            ],
        ),
        await play_q09(),
        await play(
            "Q10",
            [
                *to_readback,
                (
                    "haan theek hai",
                    [
                        tool("confirm_booking", caller_said="haan theek hai"),
                        tool("confirm_booking", caller_said="haan theek hai"),
                        text("Payment?"),
                    ],
                ),
                ("cash", [tool("choose_payment", method="cash"), text("Koi baat?")]),
                ("nahi", [tool("record_remark", remark="none"), text("Ho gaya")]),
                ("haan theek hai", [tool("confirm_booking", caller_said="haan theek hai"), text("?")]),
            ],
        ),
        await play("Q11", turns_to_home_step("remark")),
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    expected = {
        case["id"]: case["expected"]
        for case in yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8"))["cases"]
    }
    for record in records:
        record["expected"] = expected[record["id"]]
        (OUT / f"{record['id']}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(record["id"], [t["name"] for turn in record["turns"][-2:] for t in turn["tools"]], flush=True)
    test = "tests/unit/test_livekit_agents.py::test_a_failing_llm_gives_an_apology_and_the_call_goes_on"
    ran = await asyncio.to_thread(
        subprocess.run,
        [str(ROOT / ".venv/Scripts/pytest"), "-q", "-p", "no:cacheprovider", test],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    n07 = {
        "id": "N07",
        "expected": expected["N07"],
        "scripted": True,
        "pytest": test,
        "passed": ran.returncode == 0,
        "output": ran.stdout[-400:],
    }
    (OUT / "N07.json").write_text(json.dumps(n07, ensure_ascii=False, indent=1), encoding="utf-8")
    print("N07", "passed" if n07["passed"] else "failed", flush=True)


async def play_q09() -> dict[str, Any]:
    """An update chosen while HS-1001's visit is a day away; before the caller's yes, the lab's clock moves
    to one hour before the visit."""
    from scripted_llm import text, tool

    turns = [
        ("meri booking me test add karna hai", [tool("start_update_booking", reference=""), text("Number?")]),
        ("haan isi number pe", [tool("record_phone", phone=A), text("Mareez?")]),
        ("Ali Raza", [tool("record_patient", name="Ali Raza"), text("Kaunsi?")]),
        ("HS-1001 wali", [tool("choose_booking", reference="HS-1001"), text("Kya badalna hai?")]),
        ("LFT add kar do", [tool("add_tests", tests=["LFT"]), text("Card?")]),
        ("card nahi hai", [tool("apply_discount", card="none"), text("Theek?")]),
        ("haan theek hai", [tool("confirm_booking", caller_said="haan theek hai"), text("Payment?")]),
        ("cash", [tool("choose_payment", method="cash"), text("?")]),
    ]
    visit = datetime.combine(date.today() + timedelta(days=1), datetime.min.time()).replace(hour=10)

    def late(conversation: Any, index: int) -> None:
        if index == 6:  # before the yes: one hour before the visit
            conversation._calls["q"].state.clock = lambda: visit - timedelta(hours=1)

    return await play("Q09", turns, before_turn=late)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    _setup()
    os.environ.update(PGDATABASE="cll_testcases", ADAPTER_CALL_LOG="memory", ADAPTER_CALL_FEED="memory")
    load_dotenv(ROOT / ".env")
    asyncio.run(main())
