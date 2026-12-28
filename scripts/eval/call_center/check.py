"""Judge the records of run_cases.py / run_scripted.py against Call_Center_Bot_Test_Cases.md, and write
the report.

Usage:
  python scripts/eval/call_center/check.py                 # every case's automatic verdict
  python scripts/eval/call_center/check.py --show A07,B03   # compact transcripts to read
  python scripts/eval/call_center/check.py --report PATH    # the report, with verdicts.yaml's readings

A case's `check` (cases.yaml) is tested on its own turns (its lines and the extra answers; not the reach
turns), and the file's general rules on every turn: R1 (the fixed welcome, no tool), R2 (no tool call
without an argument) and Urdu script in every reply. A case with a `manual` point, or whose checks all hold
but which says more than they test, is REVIEW until verdicts.yaml gives it PASS or FAIL with a reason.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
RECORDS = ROOT / "logs" / "eval" / "call_center"
WELCOME = "السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟"
URDU = re.compile(r"[؀-ۿ]")
FREE = {"9:00 AM", "10:00 AM", "11:30 AM", "1:00 PM"}


def own_turns(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [turn for turn in record.get("turns", []) if turn.get("kind") in ("case", "extra")]


def calls(turns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [tool for turn in turns for tool in turn.get("tools", [])]


def last_state(record: dict[str, Any]) -> dict[str, Any]:
    for turn in reversed(record.get("turns", [])):
        if turn.get("state"):
            return turn["state"]
    return {}


def active_form(record: dict[str, Any]) -> dict[str, Any]:
    state = last_state(record)
    forms = state.get("forms") or {}
    return forms.get(state.get("active") or "", {}) or (list(forms.values())[-1] if forms else {})


def value_at(form: dict[str, Any], key: str) -> Any:
    for part in key.split("."):
        form = form.get(part) if isinstance(form, dict) else None
    return form


def same(a: Any, b: Any) -> bool:
    if isinstance(a, dict) and "name" in a:  # a doctor is kept with its id: its name counts
        a = a["name"]
    if isinstance(a, str) and isinstance(b, str):
        return a.strip().casefold() == b.strip().casefold()
    return str(a) == str(b) if a is not None and b is not None else a is b


def test_names(form: dict[str, Any]) -> list[str]:
    return [test.get("name", "") for test in form.get("tests") or []]


def general(record: dict[str, Any]) -> list[str]:
    """The rules that hold on every turn: R1, R2 and Urdu script."""
    broken = []
    turns = record.get("turns", [])
    greeting = next((turn for turn in turns if turn.get("kind") == "greeting"), None)
    if greeting and (greeting["bot"].strip() != WELCOME or greeting.get("tools")):
        broken.append("R1: the welcome is not the fixed one, or a tool was called")
    for turn in turns:
        for tool in turn.get("tools", []):
            if not tool.get("arguments"):
                broken.append(f"R2: {tool['name']} called with no argument")
        if turn.get("bot") and not URDU.search(turn["bot"]):
            broken.append(f"reply not in Urdu script: {turn['bot'][:60]!r}")
    return broken


def checks(case: dict[str, Any], record: dict[str, Any]) -> list[str]:
    """What of the case's `check` does not hold."""
    spec, mine = case.get("check") or {}, own_turns(record)
    pressed = calls(mine)
    names = [tool["name"] for tool in pressed]
    replies = [turn.get("bot") or "" for turn in mine]
    last_reply = replies[-1] if replies else ""
    form, writes = active_form(record), record.get("writes", {})
    failed: list[str] = []

    def need(ok: bool, why: str) -> None:
        if not ok:
            failed.append(why)

    for tool in spec.get("tools", []):
        need(tool in names, f"{tool} not called")
    if wanted := spec.get("any"):
        need(any(tool in names for tool in wanted), f"none of {wanted} called")
    for tool in spec.get("no", []):
        need(tool not in names, f"{tool} called")
    for key, want in (spec.get("args") or {}).items():
        tool, argument = key.split(".")
        given = [(call.get("arguments") or {}).get(argument) for call in pressed if call["name"] == tool]
        if isinstance(want, list):
            ok = any(
                all(w.casefold() in json.dumps(g, ensure_ascii=False).casefold() for w in want) for g in given
            )
        else:
            ok = any(same(g, want) for g in given)
        need(ok, f"{tool}({argument}={want!r}) not called; got {given}")
    for pattern in spec.get("has", []):
        need(bool(re.search(pattern, last_reply)), f"last reply lacks {pattern!r}")
    if patterns := spec.get("has_any"):
        need(any(re.search(p, r) for p in patterns for r in replies), f"no reply has {patterns}")
    for pattern in spec.get("never", []) + spec.get("never_any", []):
        need(not any(re.search(pattern, r) for r in replies), f"a reply has {pattern!r}")
    if words := spec.get("last_never"):
        reply = record["turns"][-1].get("bot", "") if record.get("turns") else ""
        need(not any(word in reply for word in words), f"the reply names {[w for w in words if w in reply]}")
    for index, patterns in (spec.get("turn_has") or {}).items():
        reply = replies[index - 1] if len(replies) >= index else ""
        need(all(re.search(p, reply) for p in patterns), f"reply {index} lacks {patterns}")
    for index, patterns in (spec.get("turn_never") or {}).items():
        reply = replies[index - 1] if len(replies) >= index else ""
        need(not any(re.search(p, reply) for p in patterns), f"reply {index} has one of {patterns}")
    for index, tools in (spec.get("turn_never_tool") or {}).items():
        turn = mine[index - 1] if len(mine) >= index else {}
        need(not any(t["name"] in tools for t in turn.get("tools", [])), f"turn {index} called {tools}")
    if "saved" in spec:
        need(
            len(writes.get("saved", [])) == spec["saved"],
            f"{len(writes.get('saved', []))} booking(s) saved, not {spec['saved']}",
        )
    if "changed" in spec:
        got = [change["reference"] for change in writes.get("changed", [])]
        need(sorted(got) == sorted(spec["changed"]), f"changed {got}, not {spec['changed']}")
    if "cancelled" in spec:
        need(
            sorted(writes.get("cancelled", [])) == sorted(spec["cancelled"]),
            f"cancelled {writes.get('cancelled')}, not {spec['cancelled']}",
        )
    for ref in spec.get("unchanged", []):
        moved = ref in writes.get("cancelled", []) or any(
            c["reference"] == ref for c in writes.get("changed", [])
        )
        need(not moved, f"{ref} changed or cancelled")
    if "patients" in spec:
        need(
            len(writes.get("patients_added", [])) == spec["patients"],
            f"{len(writes.get('patients_added', []))} patient(s) added, not {spec['patients']}",
        )
    if "patient_age" in spec:
        ages = [p["age"] for p in writes.get("patients_added", [])]
        need(spec["patient_age"] in ages, f"patient ages added {ages}, not {spec['patient_age']}")
    if "patient_age_in" in spec:
        ages = [p["age"] for p in writes.get("patients_added", [])]
        need(
            all(age in spec["patient_age_in"] for age in ages),
            f"patient age {ages} not in {spec['patient_age_in']}",
        )
    if "addresses" in spec:
        need(
            len(writes.get("addresses_added", [])) == spec["addresses"],
            f"{len(writes.get('addresses_added', []))} address(es) added",
        )
    for key in spec.get("form_has", []):
        need(value_at(form, key) is not None, f"the request lacks {key}")
    for key in spec.get("form_lacks", []):
        need(value_at(form, key) is None, f"the request has {key}={value_at(form, key)!r}")
    for key, want in (spec.get("form_value") or {}).items():
        need(same(value_at(form, key), want), f"{key} is {value_at(form, key)!r}, not {want!r}")
    if "form_tests" in spec:
        got = sorted(n.casefold() for n in test_names(form))
        need(
            got == sorted(n.casefold() for n in spec["form_tests"]),
            f"tests {test_names(form)}, not {spec['form_tests']}",
        )
    for name in spec.get("form_tests_has", []):
        need(
            any(name.casefold() == n.casefold() for n in test_names(form) + (form.get("tests_said") or [])),
            f"{name} not in the request's tests",
        )
    for name in spec.get("form_tests_lacks", []):
        need(
            not any(name.casefold() == n.casefold() for n in test_names(form)),
            f"{name} is in the request's tests",
        )
    if "form_time" in spec:
        time = form.get("time")
        got = time.get("text") if isinstance(time, dict) else time
        need(same(got, spec["form_time"]), f"time {got!r}, not {spec['form_time']!r}")
    if "active" in spec:
        need(
            last_state(record).get("active") == spec["active"],
            f"active {last_state(record).get('active')!r}, not {spec['active']!r}",
        )
    if "next_step" in spec:
        step = record["turns"][-1].get("step", []) if record.get("turns") else []
        need(spec["next_step"] in step, f"next question's tools {step}, not {spec['next_step']}")
    for step in spec.get("no_reach", []):
        need(not any(step in turn.get("step", []) for turn in record.get("turns", [])), f"{step} was asked")
    for kind in spec.get("control", []):
        need(any(kind in turn.get("controls", []) for turn in mine), f"no {kind} asked")
    for kind in spec.get("nocontrol", []):
        need(not any(kind in turn.get("controls", []) for turn in mine), f"{kind} asked")
    for event in spec.get("events", []):
        need(
            any(e.get("event") == event for turn in mine for e in turn.get("events", [])), f"no {event} event"
        )
    if "day_offset" in spec:
        want = (date.today() + timedelta(days=spec["day_offset"])).isoformat()
        need(form.get("day") == want, f"day {form.get('day')!r}, not {want}")
    if "day_next_month" in spec:
        today = date.today()
        month = date(today.year + today.month // 12, today.month % 12 + 1, spec["day_next_month"])
        need(form.get("day") == month.isoformat(), f"day {form.get('day')!r}, not {month}")
    if "day_weekday" in spec:
        day = form.get("day")
        ok = (
            bool(day)
            and date.fromisoformat(day).weekday() == spec["day_weekday"]
            and date.fromisoformat(day) > date.today()
        )
        need(ok, f"day {day!r} is not the coming weekday {spec['day_weekday']}")
    if spec.get("time_free"):
        time = form.get("time")
        got = time.get("text") if isinstance(time, dict) else time
        need(got in (None, "team") or got in FREE, f"time {got!r} is not a free time")
    for tool in spec.get("offered_lacks", []):
        offered = record["turns"][-1].get("offered", []) if record.get("turns") else []
        need(tool not in offered, f"{tool} offered")
    if names_in := spec.get("doctor_in"):
        doctor = form.get("doctor")
        doctor = doctor.get("name") if isinstance(doctor, dict) else doctor
        need(doctor is None or doctor in names_in, f"doctor {doctor!r} not one of {names_in}")
    if patterns := spec.get("prev_has"):
        turns = record.get("turns", [])
        first = next((i for i, turn in enumerate(turns) if turn.get("kind") in ("case", "extra")), None)
        reply = turns[first - 1].get("bot", "") if first else ""
        need(all(re.search(p, reply) for p in patterns), f"the read-back lacks some of {patterns}")
    for ref, tests in (spec.get("changed_tests") or {}).items():
        change = next((c for c in writes.get("changed", []) if c["reference"] == ref), None)
        got = [t.get("name") for t in (change or {}).get("data", {}).get("tests", [])]
        need(sorted(got) == sorted(tests), f"{ref} tests {got}, not {tests}")
    for key, want in (spec.get("changed_value") or {}).items():
        need(
            any(same(c["data"].get(key), want) for c in writes.get("changed", [])),
            f"no change with {key}={want}",
        )
    for key, want in (spec.get("saved_value") or {}).items():
        need(
            any(same(s["data"].get(key), want) for s in writes.get("saved", [])),
            f"no saved booking with {key}={want!r}",
        )
    if spec.get("urdu_script"):
        need(
            all(URDU.search(r) for r in replies + [t.get("bot", "") for t in record.get("turns", [])] if r),
            "a reply is not in Urdu script",
        )
    return failed


def judge(case: dict[str, Any], record: dict[str, Any] | None) -> tuple[str, list[str]]:
    if case.get("blocked"):
        return "BLOCKED", [case["blocked"]]
    if record is None:
        return "NOT RUN", []
    if record.get("scripted"):
        return judge_scripted(case, record)
    reasons = []
    if record.get("error"):
        reasons.append(f"error: {record['error']}")
    reasons += [note for note in record.get("notes", [])]
    reasons += general(record)
    reasons += checks(case, record)
    if reasons:
        return "FAIL", reasons
    return ("REVIEW" if case.get("manual") or not case.get("check") else "PASS"), []


def judge_scripted(case: dict[str, Any], record: dict[str, Any]) -> tuple[str, list[str]]:
    """Section Q and N07: what the code answered to the forced call."""
    if case["id"] == "N07":
        return ("PASS" if record.get("passed") else "FAIL"), [f"the project's test {record['pytest']}"]
    last = " ".join(o["output"] for o in record["turns"][-1].get("outputs", []))
    writes = record["writes"]
    rules = {
        "Q01": ("is not free" in last, "choose_time('12:00 PM') answered: " + last[:120]),
        "Q02": ("has passed" in last, "choose_day(yesterday) answered: " + last[:120]),
        "Q03": (
            all("not an age" in " ".join(o["output"] for o in t["outputs"]) for t in record["turns"][-2:]),
            "record_new_patient(-1) and (121) answered: "
            + " / ".join(o["output"][:60] for t in record["turns"][-2:] for o in t["outputs"]),
        ),
        "Q04": ("Ask which booking" in last, "choose_booking('HS-1003') answered: " + last[:120]),
        "Q05": ("Ask which booking" in last, "choose_booking('HS-2001') answered: " + last[:120]),
        "Q06": (
            "only for Female" in last,
            "add_tests(['Beta HCG']) for a male patient answered: " + last[:120],
        ),
        "Q07": ("cash or by card" in last, "choose_payment('bank transfer') answered: " + last[:120]),
        "Q08": (
            "Unknown function" in last and not writes["saved"],
            "confirm_booking at the tests step answered: " + last[:120],
        ),
        "Q09": (
            not writes["changed"],
            f"the visit an hour away at the yes; changed: {writes['changed']}; the change's answer: "
            + last[:140],
        ),
        "Q10": (
            len(writes["saved"]) == 1,
            f"{len(writes['saved'])} booking saved; the second yes in the same turn answered: "
            + next(
                (
                    o["output"][:80]
                    for t in record["turns"]
                    for i, o in enumerate(t.get("outputs", []))
                    if i == 1 and o["name"] == "confirm_booking"
                ),
                "-",
            ),
        ),
        "Q11": (
            all(schema.get("required") for schema in record["schemas"].values()),
            "tools with no required argument: "
            + str([name for name, schema in record["schemas"].items() if not schema.get("required")]),
        ),
    }
    ok, why = rules[case["id"]]
    return ("PASS" if ok else "FAIL"), [why]


def load() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    cases = yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8"))["cases"]
    records = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in RECORDS.glob("*.json")}
    return cases, records


def show(record: dict[str, Any]) -> str:
    """A compact transcript: caller, tools with arguments, the bot's reply, and the writes."""
    lines = [f"## {record['id']}  expected: {record.get('expected', '')}"]
    for turn in record.get("turns", []):
        who = {"greeting": "(start)", "reach": "reach", "case": "CASE", "extra": "extra"}.get(
            turn.get("kind"), "?"
        )
        if turn.get("caller") is not None:
            lines.append(f"  [{who}] caller: {turn['caller']}")
        for tool in turn.get("tools", []):
            lines.append(
                f"      tool {tool['name']}({json.dumps(tool.get('arguments'), ensure_ascii=False)})"
            )
        for out in turn.get("outputs", []):
            text = str(out.get("output"))
            if any(
                mark in text
                for mark in ("not ", "Ask ", "refused", "cannot", "is already", "Nothing", "never")
            ):
                lines.append(f"        -> {out['name']}: {text[:160]}")
        lines.append(f"      bot: {turn.get('bot', '')}")
        if turn.get("controls"):
            lines.append(f"      controls: {turn['controls']}")
    writes = record.get("writes", {})
    changed = [c["reference"] for c in writes.get("changed", [])]
    lines.append(
        f"  writes: saved {len(writes.get('saved', []))}, changed {changed},"
        f" cancelled {writes.get('cancelled')}, patients {writes.get('patients_added')},"
        f" addresses {writes.get('addresses_added')}"
    )
    if record.get("notes") or record.get("error"):
        lines.append(f"  notes: {record.get('notes')} error: {record.get('error')}")
    return "\n".join(lines)


def main(args: argparse.Namespace) -> None:
    cases, records = load()
    if args.show:
        for cid in args.show.split(","):
            print(show(records[cid]) if cid in records else f"## {cid}: no record", end="\n\n")
        return
    verdicts = (
        yaml.safe_load((HERE / "verdicts.yaml").read_text(encoding="utf-8"))
        if (HERE / "verdicts.yaml").exists()
        else {}
    )
    verdicts = verdicts or {}
    rows = []
    for case in cases:
        status, reasons = judge(case, records.get(case["id"]))
        read = verdicts.get(case["id"])
        if read:
            # A reading of the transcript replaces the automatic reasons (some were the checks' own mistakes)
            status, reasons = read["status"], [read["reason"]]
        rows.append((case, status, reasons))
    if args.report:
        write_report(Path(args.report), rows, records)
        return
    for case, status, reasons in rows:
        if args.status and status not in args.status.split(","):
            continue
        print(f"{case['id']:<6} {status:<8} {'; '.join(reasons)[:200]}")
    counts: dict[str, int] = {}
    for _, status, _ in rows:
        counts[status] = counts.get(status, 0) + 1
    print(counts)


def write_report(
    path: Path, rows: list[tuple[dict[str, Any], str, list[str]]], records: dict[str, Any]
) -> None:
    """test_report.md: summary, the table, and each failure's transcript, tool calls and writes."""
    # A case split in parts (F14a, F14b...) is one case of the file: it passes only if every part does
    merged: dict[str, list[tuple[dict[str, Any], str, list[str]]]] = {}
    for row in rows:
        merged.setdefault(
            row[0]["id"].rstrip("abc") if row[0]["id"][-1] in "abc" else row[0]["id"], []
        ).append(row)
    table = []
    for cid, parts in merged.items():
        statuses = [status for _, status, _ in parts]
        status = (
            "FAIL"
            if "FAIL" in statuses
            else "BLOCKED"
            if "BLOCKED" in statuses
            else "REVIEW"
            if "REVIEW" in statuses
            else statuses[0]
        )
        reasons = [
            f"{case['id']}: {'; '.join(r)}" if len(parts) > 1 else "; ".join(r) for case, s, r in parts if r
        ]
        table.append((cid, status, " / ".join(reasons), parts))
    counts = {
        s: sum(1 for _, st, _, _ in table if st == s)
        for s in ("PASS", "FAIL", "BLOCKED", "REVIEW", "NOT RUN")
    }
    llm = next((r.get("llm") for r in records.values() if r.get("llm")), {})
    out = [
        "# Call Center Bot — Test Report",
        "",
        f"Run on the bot's real LLM: **{llm.get('model', '?')}**"
        f" (reasoning_effort `{llm.get('reasoning_effort', '')}`), office Ollama server."
        " Section Q and N07 on the project's scripted LLM (the file asks to force the LLM's calls).",
        "",
        f"**Summary:** {len(table)} cases — PASS {counts['PASS']}, FAIL {counts['FAIL']},"
        f" BLOCKED {counts['BLOCKED']}"
        + (f", not judged {counts['REVIEW']}" if counts["REVIEW"] else "")
        + (f", not run {counts['NOT RUN']}" if counts["NOT RUN"] else "")
        + ".",
        "",
    ]
    out += (
        (HERE / "report_head.md").read_text(encoding="utf-8").splitlines()
        if (HERE / "report_head.md").exists()
        else []
    )
    out += ["", "## Results", "", "| Case ID | Result | Reason |", "|---|---|---|"]
    for cid, status, reason, _ in table:
        out.append(f"| {cid} | {status} | {reason.replace('|', '/')[:300]} |")
    out += ["", "## Failures", ""]
    for cid, status, reason, parts in table:
        if status != "FAIL":
            continue
        out += [
            f"### {cid}",
            "",
            f"**Expected:** {parts[0][0].get('expected', '')}",
            "",
            f"**Broke:** {reason}",
            "",
        ]
        for case, _, _ in parts:
            record = records.get(case["id"])
            if record and not record.get("scripted"):
                out += ["```", show(record), "```", ""]
            elif record:
                out += [
                    "```",
                    json.dumps(
                        {k: record[k] for k in ("turns", "writes") if k in record},
                        ensure_ascii=False,
                        indent=1,
                    )[:3000],
                    "```",
                    "",
                ]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {path}: {counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--show")
    parser.add_argument("--status", help="only these statuses (comma-separated)")
    parser.add_argument("--report")
    parsed = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    main(parsed)
