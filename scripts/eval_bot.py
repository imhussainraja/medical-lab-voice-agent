"""Play caller lines to the bot on its real LLM and score which tools it pressed.

Usage: python scripts/eval_bot.py <cases.yaml> [<more.yaml> ...] [--runs 3] [--only NAME] [--jobs 2]
       [--base-url URL] [--model NAME] [--reasoning-effort none|medium] [--seed scripts/eval/seed.yaml]
  The LLM comes from .env (LLM_*); the options try another without changing .env.

The models answer the same line differently run to run, so each case is played several times, each run on
a conversation of its own. A case plays its `before` lines first (each must press its tool, or 'none' no
tool, or the run is not counted), then its own `says` line, or its `turns` one after another (a whole
call). A turn passes when a tool in `expect` was pressed ('none': no tool at all; 'any': whatever), none
in `never`, and the reply has every pattern (a regular expression) in `reply_has` and none in
`reply_never` nor in the file's `reply_never` (checked on every turn); `form_has` and `form_lacks` name
answers the active request must still have or must not have taken, and `events_never` control events
(transfer, hangup) the turn must not ask for: so a value the code refused is not counted against the
model when the outcome is right. A case passes when all its turns pass and its `after` holds: `saved`
bookings and `patients_added` (new patients registered), each a number. A tool is a name, or
name(arg=value) to check one argument (name(arg~text): the argument contains the text, case aside).
`aliases` read an old tool as a new one.

Nothing leaves the run: calls are not logged, bookings, patients and addresses are kept in memory, and
the lab system's data comes from the seed file (adapters/memory/patients.py); a case's `bookings` names
the seed's open bookings to start with. Results also go to logs/eval/<time>_<file>.json.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from cll_bot.config.container import Container

PATTERN = re.compile(r"(\w+)(?:\((\w+)([=~])([^)]*)\))?$")
NONE = "none"
ANY = "any"  # any tools or none: only `never`, the reply and `after` are checked
SEED = Path(__file__).parent / "eval" / "seed.yaml"


@dataclass(frozen=True)
class Pressed:
    name: str
    arguments: dict[str, Any]

    def matches(self, spec: str) -> bool:
        found = PATTERN.match(spec.strip())
        if not found:
            raise ValueError(f"Not a tool: {spec!r}")
        name, argument, how, value = found.groups()
        if self.name != name:
            return False
        if argument is None:
            return True
        given = self.arguments.get(argument)
        shown = json.dumps(given, ensure_ascii=False) if isinstance(given, (list, dict)) else str(given)
        return value.casefold() in shown.casefold() if how == "~" else shown == value

    def __str__(self) -> str:
        shown = ", ".join(f"{key}={value!r}" for key, value in self.arguments.items())
        return f"{self.name}({shown})"


@dataclass
class Turn:
    says: str
    expect: list[str]
    never: list[str] = field(default_factory=list)
    reply_never: list[str] = field(default_factory=list)  # patterns the reply must not have
    reply_has: list[str] = field(default_factory=list)  # patterns the reply must have
    form_has: list[str] = field(default_factory=list)  # answers the active request still has after it
    form_lacks: list[str] = field(default_factory=list)  # answers it must not have
    events_never: list[str] = field(default_factory=list)  # control events (transfer, hangup) not asked

    def failed(
        self, pressed: list[Pressed], reply: str, banned: list[str], bot: dict[str, Any] | None = None
    ) -> str | None:
        """Why the turn failed; None when it passed. `bot`: the turn's bot event (state, control events)."""
        if ANY not in self.expect and not any(
            (spec == NONE and not pressed) or any(p.matches(spec) for p in pressed) for spec in self.expect
        ):
            return f"expected {' or '.join(self.expect)}"
        if unwanted := [spec for spec in self.never if any(p.matches(spec) for p in pressed)]:
            return f"pressed {', '.join(unwanted)}"
        if missing := [pattern for pattern in self.reply_has if not re.search(pattern, reply)]:
            return f"reply lacks {missing}"
        if found := [pattern for pattern in self.reply_never + banned if re.search(pattern, reply)]:
            return f"reply has {found}"
        state = (bot or {}).get("state") or {}
        form = (state.get("forms") or {}).get(state.get("active") or "", {})
        if missing := [answer for answer in self.form_has if answer not in form]:
            return f"the request lost {missing}"
        if kept := [answer for answer in self.form_lacks if answer in form]:
            return f"the request took {kept}"
        if asked := [kind for kind in self.events_never if kind in (bot or {}).get("events", [])]:
            return f"asked for {asked}"
        return None


@dataclass
class Case:
    name: str
    turns: list[Turn]
    before: list[tuple[str, str]] = field(default_factory=list)  # (words, the tool they must press)
    bookings: list[str] = field(default_factory=list)  # the seed's open bookings to start with
    after: dict[str, int] = field(default_factory=dict)  # saved, patients_added


def _turn(item: dict[str, Any]) -> Turn:
    return Turn(
        says=item["says"],
        expect=list(item["expect"]),
        never=list(item.get("never", [])),
        reply_never=list(item.get("reply_never", [])),
        reply_has=list(item.get("reply_has", [])),
        form_has=list(item.get("form_has", [])),
        form_lacks=list(item.get("form_lacks", [])),
        events_never=list(item.get("events_never", [])),
    )


def load(path: Path) -> tuple[list[Case], dict[str, Pressed], list[str]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    prefixes: dict[str, list[list[str]]] = data.get("before", {})
    aliases = {}
    for old, new in (data.get("aliases") or {}).items():
        name, argument, _, value = PATTERN.match(new).groups()
        aliases[old] = Pressed(name, {argument: value} if argument else {})
    cases = [
        Case(
            name=item["name"],
            turns=[_turn(turn) for turn in item["turns"]] if "turns" in item else [_turn(item)],
            before=[tuple(turn) for prefix in item.get("before", []) for turn in prefixes[prefix]],
            bookings=list(item.get("bookings", [])),
            after=dict(item.get("after", {})),
        )
        for item in data["cases"]
    ]
    return cases, aliases, list(data.get("reply_never", []))


def _services(conversation: Any) -> Any:
    """The CLL services the conversation owns (with the memory adapters' records)."""
    return next(owned for owned in conversation.owned if hasattr(owned, "requests"))


async def play(case: Case, caller: str, aliases: dict[str, Pressed], banned: list[str]) -> dict[str, Any]:
    """One run of a case, on a conversation of its own: each turn's tools and reply, and where it failed
    (or where its `before` went wrong, then the run is not counted)."""
    os.environ["MEMORY_BOOKINGS"] = ",".join(case.bookings)  # read as the container builds, right below
    conversation = Container.from_env().conversation()
    pressed: list[Pressed] = []

    asked_again: list[bool] = []  # a reply with no tool asked once more: whether a tool came then
    bot: dict[str, Any] = {}  # the turn's bot event

    def listen(call_id: str, event: str, details: Any) -> None:
        if event == "bot":
            bot.clear()
            bot.update(details)
        if event == "asked_again":
            asked_again.append(bool(details.get("tool_called")))
        if event == "tool_call":
            alias = aliases.get(details["name"])
            arguments = details.get("arguments") or {}
            pressed.append(
                Pressed(alias.name, {**arguments, **alias.arguments})
                if alias
                else Pressed(details["name"], arguments)
            )

    conversation.listeners.append(listen)
    call_id = f"eval-{uuid.uuid4().hex[:8]}"
    played: list[dict[str, Any]] = []
    try:
        await conversation.start_call(call_id, caller)
        for words, tool in case.before:
            pressed.clear()
            result = await conversation.handle_turn(call_id, words)
            if not (tool == NONE and not pressed) and not any(p.matches(tool) for p in pressed):
                return {
                    "counted": False,
                    "before": words,
                    "pressed": [str(p) for p in pressed],
                    "reply": result.reply,
                }
        failed = None
        for number, turn in enumerate(case.turns, 1):
            pressed.clear()
            asked_again.clear()
            started = time.monotonic()
            result = await conversation.handle_turn(call_id, turn.says)
            why = turn.failed(pressed, result.reply, banned, bot)
            played.append(
                {
                    "says": turn.says,
                    "pressed": [str(p) for p in pressed],
                    "reply": result.reply,
                    "seconds": round(time.monotonic() - started, 1),
                    **({"asked_again": list(asked_again)} if asked_again else {}),
                    **({"failed": why} if why else {}),
                }
            )
            if why:
                failed = f"turn {number} ({turn.says}): {why}"
                break
        if failed is None and case.after:
            services = _services(conversation)
            found = {
                "saved": len(services.requests.saved),
                "patients_added": len(getattr(services.patients, "added", [])),
            }
            wrong = [
                f"{key} {found[key]}, not {want}" for key, want in case.after.items() if found[key] != want
            ]
            failed = "; ".join(wrong) or None
        return {"counted": True, "passed": failed is None, "failed": failed, "turns": played}
    finally:
        await conversation.end_call(call_id)
        await conversation.close()


async def main(args: argparse.Namespace) -> None:
    results: dict[str, list[dict[str, Any]]] = {}
    totals = [0, 0]
    gate = asyncio.Semaphore(args.jobs)

    async def one(case: Case, aliases: dict[str, Pressed], banned: list[str]) -> dict[str, Any]:
        async with gate:
            return await play(case, args.caller, aliases, banned)

    for path in args.cases:
        cases, aliases, banned = load(path)
        if args.only:
            cases = [case for case in cases if any(part in case.name for part in args.only.split(","))]
        for case in cases:
            runs = results[case.name] = list(
                await asyncio.gather(*(one(case, aliases, banned) for _ in range(args.runs)))
            )
            counted = [run for run in runs if run["counted"]]
            passed = sum(run["passed"] for run in counted)
            totals[0] += passed
            totals[1] += len(counted)
            skipped = f", {len(runs) - len(counted)} not counted" if len(counted) < len(runs) else ""
            print(f"{case.name:<34} {passed}/{len(counted)}{skipped}   {case.turns[-1].says}", flush=True)
            for run in runs:
                if not run["counted"]:
                    print(f"    before '{run['before']}' pressed {', '.join(run['pressed']) or 'none'}")
                elif not run["passed"]:
                    last = run["turns"][-1] if run["turns"] else {}
                    again = f" (asked again: {last['asked_again']})" if last.get("asked_again") else ""
                    print(
                        f"    {run['failed']} | pressed {', '.join(last.get('pressed', [])) or 'none'}{again}"
                    )
                    print(f"      {last.get('reply', '')}")
    print(f"\nTotal: {totals[0]}/{totals[1]} passed")
    stem = "+".join(path.stem for path in args.cases)
    out = Path("logs/eval") / f"{time.strftime('%Y%m%d-%H%M%S')}_{stem}_{args.label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cases", type=Path, nargs="+")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--only", help="only cases whose name contains this (several: comma-separated)")
    parser.add_argument("--jobs", type=int, default=1, help="runs played at the same time")
    parser.add_argument("--caller", default="03009999999", help="the test number the user gave")
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--reasoning-effort", help="'none' turns Ollama's thinking off, 'medium' on")
    parser.add_argument("--seed", type=Path, default=SEED, help="the lab system's data for the runs")
    parser.add_argument("--label", default="run", help="a word for the results file's name")
    parsed = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    # Not the call log or live screen (a run of many test calls would fill them); bookings, patients and
    # addresses kept only in memory, the lab system's data from the seed: test calls must leave nothing
    os.environ.update(
        ADAPTER_CALL_LOG="memory",
        ADAPTER_CALL_FEED="memory",
        ADAPTER_REQUESTS="memory",
        ADAPTER_PATIENTS="memory",
        ADAPTER_HOME_SAMPLING="memory",
        MEMORY_SEED=str(parsed.seed),
    )
    if parsed.base_url:
        os.environ["LLM_BASE_URL"] = parsed.base_url
    if parsed.model:
        os.environ["LLM_MODEL"] = parsed.model
    if parsed.reasoning_effort is not None:
        os.environ["LLM_REASONING_EFFORT"] = parsed.reasoning_effort
    load_dotenv()  # does not override what is set above
    asyncio.run(main(parsed))
