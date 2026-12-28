"""Play Call_Center_Bot_Test_Cases.md's cases on the bot with its real LLM, and keep every call's record.

Usage: python scripts/eval/call_center/run_cases.py [--only A01,B02] [--sections P,A]
                                                    [--cases cases.yaml] [--live]

With --live each call goes to the live call screen of a chat server run on the test database:
  PGDATABASE=cll_testcases CALL_FEED_CHANNEL=call_events_testcases CHAT_UI_PORT=8091 \\
    python -m cll_bot.apps.text_api
then http://127.0.0.1:8091/live.

The LLM comes from .env (LLM_*). The lab's tests and doctors come from the database cll_testcases
(fixtures.py), patients, saved addresses, open bookings and free times from seed.yaml, in memory: nothing
reaches the bot's own database. A case's caller lines are sent exactly as written; `reach` brings the call
to a step first with the shortest normal answers (section P), noted in the record as such. Mocks are the
project's own test fakes: Fleet down (tests/cll_fakes.FleetDown) and the request store down (StoreDown in
tests/unit/test_cll_home_sampling.py).

Each case's record goes to logs/eval/call_center/<id>.json: every turn's caller line (and whether it was
the case's own or a reach answer), the bot's reply, the tools called with their arguments and results,
the state after the turn, the control events, and the lab data written (bookings saved, changed and
cancelled, patients and addresses added). check.py judges them.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
OUT = ROOT / "logs" / "eval" / "call_center"
A, B = "03001234567", "03219876543"
MAX_REACH_TURNS = 16  # a step not reached in this many normal answers fails the case

# The shortest normal answer to each step (section P), by the tool that takes it; {...} from the case
ANSWERS = {
    "record_new_patient": "{new_patient}",
    "choose_patient": "{patient}",
    "confirm_patient": "haan",
    "record_patient": "{patient}",
    "record_phone": "haan isi number pe",
    "choose_booking": "{booking}",
    "choose_saved_address": "{address}",
    "record_new_address": "{new_address}",
    "record_landmark": "koi landmark nahi",
    "add_tests": "{test}",
    "apply_discount": "card nahi hai",
    "choose_day": "kal",
    "choose_time": "10 baje",
    "confirm_booking": "jee bilkul theek hai",
    "choose_payment": "cash",
    "record_remark": "nahi kuch nahi",
    "confirm_cancel": "haan cancel karo",
    "choose_doctor_by_name": "{doctor_kind}",
    "choose_specialty": "{doctor_kind}",
    "choose_branch": "{branch}",
    "choose_doctor": "{doctor}",
    "confirm_doctor": "haan theek hai",
}
CONTEXT = {
    "patient": "Ali Raza",
    "new_patient": "30 saal mard",
    "booking": "kal wali",
    "address": "Johar Town wala",
    "new_address": "House 45, Street 9, DHA Phase 5, Lahore",
    "test": "CBC",
    "doctor_kind": "dil ka doctor",
    "branch": "Johar Town",
    "doctor": "Dr Ahmed Khan",
    "start": "ghar pe test karwana hai",
    "change": "isme Vitamin D add kar do",
    "anything_else": "nahi shukriya",
}


def _tests_import() -> tuple[Any, Any]:
    """The project's own test fakes: Fleet down, and the request store down."""
    sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests" / "unit")]
    from cll_fakes import FleetDown
    from test_cll_home_sampling import StoreDown

    return FleetDown, StoreDown


class Call:
    """One case's calls on one conversation, and their record."""

    def __init__(self, case: dict[str, Any], defaults: dict[str, Any]) -> None:
        from cll_bot.adapters.livekit_agents.cll.conversation import CllFormsConversation
        from cll_bot.adapters.livekit_agents.config import AgentLlmConfig, TurnConfig
        from cll_bot.adapters.livekit_agents.model import AgentLlm
        from cll_bot.adapters.memory.patients import MemoryHomeSampling, MemoryPatientLookup
        from cll_bot.adapters.memory.requests import MemoryRequestStore, _seeded
        from cll_bot.adapters.postgres.knowledge import PostgresKnowledgeBase

        self.case = case
        self.context = {**CONTEXT, **defaults, **case.get("context", {})}
        seed = yaml.safe_load((HERE / "seed.yaml").read_text(encoding="utf-8"))
        seed.update(copy.deepcopy(case.get("seed", {})))
        groups = case.get("bookings", defaults.get("bookings", []))
        rows = [row for row in seed.get("bookings", {}).get("fixture", []) if row["reference"] in groups]
        rows += case.get("extra_bookings", [])
        self.store = MemoryRequestStore([_seeded(row) for row in rows])
        self.before = {ref: (wf, req.data, req.status.value) for ref, (wf, req) in self.store.kept.items()}
        self.patients = MemoryPatientLookup(seed)
        fleet_down, store_down = _tests_import()
        fleet = fleet_down() if case.get("fleet") == "down" else MemoryHomeSampling(seed)
        if case.get("store") == "down":
            self.store.save = store_down().save
        self.conversation = CllFormsConversation.with_llm(
            AgentLlm(AgentLlmConfig.from_env()),
            TurnConfig.from_env(),
            knowledge=PostgresKnowledgeBase.from_env(),
            patients=self.patients,
            home_sampling=fleet,
            requests=self.store,
        )
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.conversation.listeners.append(lambda _call, event, details: self.events.append((event, details)))
        if os.environ.get("ADAPTER_CALL_FEED") == "postgres":  # --live: each call on the live call screen
            from cll_bot.config.container import Container

            feed = Container.from_env().build("call_feed")
            self.conversation.listeners.append(feed.record)
            self.conversation.owned.append(feed)
        self.turns: list[dict[str, Any]] = []
        self.call_id = ""
        self.calls = 0
        self.notes: list[str] = []

    @property
    def agent(self) -> Any:
        return self.conversation._calls[self.call_id].session.current_agent

    async def start(self) -> None:
        self.calls += 1
        self.call_id = f"case-{self.case['id']}-{self.calls}-{uuid.uuid4().hex[:6]}"
        mark = len(self.events)
        result = await self.conversation.start_call(self.call_id, self.case.get("caller", A))
        self.turns.append(
            {"call": self.calls, "caller": None, "kind": "greeting", **self._since(mark, result)}
        )

    async def say(self, words: str, kind: str) -> dict[str, Any]:
        mark = len(self.events)
        started = time.monotonic()
        result = await self.conversation.handle_turn(self.call_id, words)
        turn = {"call": self.calls, "caller": words, "kind": kind, **self._since(mark, result)}
        turn["seconds"] = round(time.monotonic() - started, 1)
        self.turns.append(turn)
        return turn

    def _since(self, mark: int, result: Any) -> dict[str, Any]:
        events = self.events[mark:]
        tools = [{"name": d["name"], "arguments": d.get("arguments")} for e, d in events if e == "tool_call"]
        outputs = [{"name": d["name"], "output": d.get("output")} for e, d in events if e == "tool_output"]
        bot = next((d for e, d in reversed(events) if e == "bot"), {})
        others = [
            {"event": e, **d} for e, d in events if e in ("asked_again", "lab_failed", "kept_at_end", "error")
        ]
        try:
            _, step = self.step()
            offered = sorted(tool.id for tool in self.agent.tools)
        except (KeyError, RuntimeError):  # the call is over
            step, offered = [], []
        return {
            "bot": result.reply,
            "tools": tools,
            "outputs": outputs,
            "controls": [event.kind for event in result.events],
            "state": bot.get("state"),
            "step": step,  # the tools that take the answer to the question asked now
            "offered": offered,
            "events": others,
        }

    def step(self) -> tuple[str | None, list[str]]:
        """The active request and the tools that take the answer to its current question."""
        agent = self.agent
        tools = [tool for tool in getattr(agent, "_answer_tools", "").split(" or ") if tool]
        return agent.state.active, tools

    def answer(self, active: str | None, tools: list[str]) -> str:
        """The shortest normal answer to the current question (section P)."""
        context = self.context
        if active is None:
            return context["start"] if not self._did_anything() else context["anything_else"]
        if not tools:  # a change's "what to change", or a question with no tool of its own
            return context["change"]
        if "choose_booking" in tools and active == "home_sampling":
            return context.get("open_choice", "naya booking")
        first = next((tool for tool in ANSWERS if tool in tools), tools[0])
        return ANSWERS.get(first, "haan").format(**context)

    def _did_anything(self) -> bool:
        return any(turn["tools"] for turn in self.turns)

    def at(self, target: str) -> bool:
        active, tools = self.step()
        if target == "anything_else":
            return active is None and self._did_anything()
        if target == "what_to_change":
            return active == "update_booking" and not tools
        return target in tools

    async def reach(self, target: str) -> bool:
        for _ in range(MAX_REACH_TURNS):
            if self.at(target):
                return True
            if "hangup" in self.agent.state.asked:
                break
            active, tools = self.step()
            await self.say(self.answer(active, tools), "reach")
        if self.at(target):
            return True
        self.notes.append(f"step {target} not reached with normal answers")
        return False

    def writes(self) -> dict[str, Any]:
        """The lab data the case wrote: bookings saved, changed and cancelled; patients and addresses."""
        changed, cancelled = [], []
        for ref, (_wf, request) in self.store.kept.items():
            if ref not in self.before:
                continue
            _, data, status = self.before[ref]
            if request.status.value != status:
                cancelled.append(ref)
            elif request.data != data:
                changed.append({"reference": ref, "data": request.data})
        return {
            "saved": [{"workflow": wf, "call": call, "data": data} for wf, call, data in self.store.saved],
            "changed": changed,
            "cancelled": cancelled,
            "patients_added": [
                {"phone": phone, "name": p.name, "age": p.age, "gender": p.gender}
                for phone, p in self.patients.added
            ],
            "addresses_added": [
                {"phone": phone, "address": address, "landmark": landmark}
                for phone, address, landmark in self.patients.added_addresses
            ],
        }

    async def close(self) -> None:
        if self.call_id in self.conversation._calls:
            await self.conversation.end_call(self.call_id)
        await self.conversation.close()


async def run_case(case: dict[str, Any], defaults: dict[str, Any]) -> dict[str, Any]:
    call = Call(case, defaults)
    started = time.monotonic()
    error = None
    try:
        await call.start()
        for action in case.get("do", []):
            if "say" in action:
                if (asked := action.get("if_asked")) and asked not in call.step()[1]:
                    continue  # an extra answer only to the question it is for
                await call.say(action["say"], "extra" if action.get("extra") else "case")
            elif "reach" in action:
                if not await call.reach(action["reach"]):
                    break
            elif "new_call" in action:
                await call.conversation.end_call(call.call_id)
                await call.start()
    except Exception as e:  # recorded, the run goes on with the next case
        error = f"{type(e).__name__}: {e}"
    finally:
        record = {
            "id": case["id"],
            "expected": case.get("expected", ""),
            "turns": call.turns,
            "writes": call.writes(),
            "notes": call.notes,
            "error": error,
            "seconds": round(time.monotonic() - started, 1),
        }
        await call.close()
    return record


async def main(args: argparse.Namespace) -> None:
    data = yaml.safe_load((HERE / args.cases).read_text(encoding="utf-8"))
    defaults = data.get("defaults", {})
    cases = data["cases"]
    if args.only:
        wanted = set(args.only.split(","))
        cases = [case for case in cases if case["id"] in wanted]
    if args.sections:
        sections = args.sections.split(",")
        cases = [case for case in cases if case["id"].rstrip("0123456789ab") in sections]
    cases = [case for case in cases if not case.get("blocked") and not case.get("scripted")]
    OUT.mkdir(parents=True, exist_ok=True)
    from cll_bot.adapters.livekit_agents.config import AgentLlmConfig

    config = AgentLlmConfig.from_env()
    print(
        f"LLM {config.model} at {config.base_url}, reasoning_effort={config.reasoning_effort!r}", flush=True
    )
    for case in cases:
        record = await run_case(case, defaults)
        record["llm"] = {"model": config.model, "reasoning_effort": config.reasoning_effort}
        (OUT / f"{case['id']}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        tools = [t["name"] for turn in record["turns"] if turn["kind"] != "reach" for t in turn["tools"]]
        flag = f" ERROR {record['error']}" if record["error"] else ""
        print(
            f"{case['id']:<6} {record['seconds']:6.1f}s {len(record['turns']):>2} turns"
            f"  {', '.join(tools)}{flag}",
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", default="cases.yaml")
    parser.add_argument("--only")
    parser.add_argument("--sections")
    parser.add_argument("--live", action="store_true", help="send each call to the live call screen (/live)")
    parsed = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "src"))
    os.environ.update(
        PGDATABASE="cll_testcases",
        ADAPTER_CALL_LOG="memory",
        ADAPTER_CALL_FEED="postgres" if parsed.live else "memory",
        # a channel of its own: the test calls never reach the bot's own live screen
        CALL_FEED_CHANNEL="call_events_testcases",
    )
    load_dotenv(ROOT / ".env")  # does not override what is set above
    asyncio.run(main(parsed))
