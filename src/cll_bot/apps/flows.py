"""Workflow pages of the chat test screen (the user, 2026-12-02): the home sampling diagrams drawn in the
browser (http://127.0.0.1:8090/flows, a button switches between the design and what the bot does), and
the design's steps in call order (/flows/steps).

Both read docs/flows/ on every load, so they always show the files as they are: the steps are taken from
the design diagram itself (its boxes, their tools and data, and the arrows out of each), not written twice.
"""

from __future__ import annotations

import html
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from cll_bot.apps.live_calls import UI
from cll_bot.core.env import env_str

FLOWS = Path(env_str("FLOWS_DIR", str(Path(__file__).resolve().parents[3] / "docs" / "flows")))
DIAGRAMS = {"design": "home_sampling.design.mmd", "bot": "home_sampling.bot.mmd"}  # only home sampling

# A node with its label: box["..."], question{"..."}, start((Start)). Labels never hold a '"' (house style).
NODE = re.compile(r'\b([A-Za-z]\w*)(?:\["(.*?)"\]|\{"(.*?)"\}|\(\((.*?)\)\))')
# An arrow, once its nodes are bare ids: a --> b, a -->|label| b, a -.->|label| b, a -. label .-> b
ARROW = re.compile(r"^(\w+)\s*(?:-\.?->\s*(?:\|(.*?)\|)?|-\.\s*(.*?)\s*\.->)\s*(\w+)$")
SKIPPED = ("%%", "classDef", "style ", "direction ", "flowchart")
NOTES = "notes"  # the subgraph of side notes (no arrows)
NUMBERED = re.compile(r"^(\d+)\s")  # a part named '1 · New booking'
# A box placed beside a step with an invisible link (box ~~~ step): the flow in brief, not a step
PLACED = re.compile(r"^(\w+)\s*~~~\s*\w+$")
JUMP = re.compile(r"^→\s*(\d+)$")  # a circle that goes on in part 2: (("→ 2"))

router = APIRouter()


@router.get("/flows", include_in_schema=False)
async def diagrams_page() -> FileResponse:
    return FileResponse(UI / "flows.html")


@router.get("/flows/steps", include_in_schema=False)
async def steps_page() -> FileResponse:
    return FileResponse(UI / "steps.html")


@router.get("/api/flows/{which}")
async def diagram(which: str) -> dict[str, str]:
    """A diagram's Mermaid text, as the file holds it, and when the file last changed."""
    path = _path(which)
    changed = datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()
    return {"which": which, "file": path.name, "text": path.read_text(encoding="utf-8"), "changed": changed}


@router.get("/api/steps")
async def steps() -> dict[str, Any]:
    """The design's steps in call order."""
    return parse(_path("design").read_text(encoding="utf-8"))


def _path(which: str) -> Path:
    name = DIAGRAMS.get(which)
    if name is None:
        raise HTTPException(404, f"no diagram '{which}': one of {', '.join(DIAGRAMS)}")
    path = FLOWS / name
    if not path.is_file():
        raise HTTPException(404, f"{name} is not in {FLOWS}")
    return path


def parse(text: str) -> dict[str, Any]:
    """A flowchart in the house style (workflow-diagram skill) as steps: its parts, each box once where
    it is first drawn, with its kind (from the class lines), what happens, its tools and data, and where
    each arrow out of it leads; the flow in brief; and the notes.

    A part is a subgraph (its title names it; numbered ones, '1 · New booking', are listed by number, as
    the file may hold them in another order for the picture's sake) or, outside subgraphs, a group of
    lines between blank lines (named by the opening part's arrow into it). A circle such as (("→ 4"))
    with no arrow out goes on in part 4. A box placed with an invisible link (`points ~~~ greet`, the
    focus points of 2026-12-07) is the flow in brief: its bold title and the lines of its small text.
    """
    title = next((line[6:].strip() for line in text.splitlines() if line.startswith("title:")), "")
    parts: list[tuple[str, list[str]]] = [("", [])]  # (the subgraph's title, its nodes)
    nodes: dict[str, dict[str, Any]] = {}
    arrows: list[tuple[str, str, str]] = []  # (from, label, to)
    kinds: dict[str, str] = {}
    notes: list[str] = []
    placed: list[str] = []
    in_notes = in_group = False
    for raw in text.split("flowchart", 1)[-1].splitlines()[1:]:
        line = raw.strip()
        if line.startswith("subgraph"):
            name, _, rest = line[len("subgraph") :].strip().partition(" ")
            in_notes, in_group = name == NOTES, name != NOTES
            if in_group:
                named = re.search(r'\["(.*?)"\]', rest)
                parts.append((named.group(1) if named else name, []))
            continue
        if line == "end":
            if in_group:
                parts.append(("", []))
            in_notes = in_group = False
            continue
        if in_notes:
            notes += [node for node, _ in _nodes(line, nodes)]
            continue
        if not line:
            if parts[-1][1] and not in_group:
                parts.append(("", []))
            continue
        if line.startswith("class "):
            ids, kind = line[6:].rsplit(" ", 1)
            kinds.update(dict.fromkeys(ids.split(","), kind))
            continue
        if line.startswith(SKIPPED):
            continue
        if found := PLACED.match(line):
            placed.append(found[1])
            continue
        parts[-1][1].extend(node for node, new in _nodes(line, nodes) if new)
        if arrow := ARROW.match(NODE.sub(r"\1", line)):
            source, label, dotted_label, target = arrow.groups()
            arrows.append((source, (label or dotted_label or "").strip('"'), target))
    parts = [(named, [node for node in part if node not in placed]) for named, part in parts]
    parts = [part for part in parts if part[1]]

    def step(node: str) -> dict[str, Any]:
        out = [
            {"label": label, "to": to, "title": nodes[to]["title"]} for at, label, to in arrows if at == node
        ]
        return {"id": node, "kind": kinds.get(node, "step"), **nodes[node], "next": out}

    opening = set(parts[0][1]) if parts else set()
    sections = []
    for number, (named, part) in enumerate(parts):
        into = next((label for at, label, to in arrows if at in opening and to == part[0] and label), "")
        name = named or ("Start" if number == 0 else into or "Every request")
        sections.append({"title": name, "steps": [step(node) for node in part]})
    first, *rest = sections
    rest.sort(key=lambda section: int(found[1]) if (found := NUMBERED.match(section["title"])) else 0)
    sections = [first, *rest]
    _link_jumps(sections)
    return {
        "title": title,
        "summary": [_brief(node, text) for node in placed],
        "sections": sections,
        "notes": [nodes[node] for node in notes],
    }


def _link_jumps(sections: list[dict[str, Any]]) -> None:
    """A circle "→ 4" with no arrow out leads to part 4 (its anchor is part-<index> on the steps page)."""
    numbered = {
        found[1]: index for index, part in enumerate(sections) if (found := NUMBERED.match(part["title"]))
    }
    for section in sections:
        for step in section["steps"]:
            found = JUMP.match(step["title"])
            if step["kind"] == "jump" and not step["next"] and found and found[1] in numbered:
                index = numbered[found[1]]
                step["next"] = [{"label": "", "to": f"part-{index}", "title": sections[index]["title"]}]


def _brief(node: str, text: str) -> dict[str, Any]:
    """A placed box as the flow in brief: its first bold text, and each line of its small text, without
    the number it starts with (the page numbers them)."""
    label = re.search(rf'\b{node}\["(.*?)"\]', text)
    written = label.group(1) if label else ""
    head = re.search(r"<b>(.*?)</b>", written)
    small = re.search(r"<small>(.*?)</small>", written)
    lines = [_text(line) for line in small.group(1).split("<br/>")] if small else []
    return {
        "title": _text(head.group(1)) if head else node,
        "points": [re.sub(r"^\d+\s+", "", line) for line in lines if line],
    }


def _nodes(line: str, known: dict[str, dict[str, Any]]) -> list[tuple[str, bool]]:
    """The nodes drawn with a label on the line, each recorded the first time: (id, first time)."""
    found = []
    for match in NODE.finditer(line):
        node, label = match.group(1), next(part for part in match.groups()[1:] if part is not None)
        first = node not in known
        if first:
            known[node] = _label(label)
        found.append((node, first))
    return found


def _label(label: str) -> dict[str, Any]:
    """A box's text: what happens (its bold part), the small line under it, and the tools named in code."""
    label = label.strip('"')  # a circle's quoted text: (("→ 2"))
    small = re.search(r"<small>(.*?)</small>", label)
    bold = re.findall(r"<b>(.*?)</b>", label)
    head = " ".join(bold) if bold else re.sub(r"<small>.*?</small>", "", label)
    return {
        "title": _text(head.replace("<br/>", " ")),
        "detail": _text(small.group(1).replace("<br/>", "\n")) if small else "",
        "tools": re.findall(r"<code>(.*?)</code>", label),
    }


def _text(part: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", part)).strip()
