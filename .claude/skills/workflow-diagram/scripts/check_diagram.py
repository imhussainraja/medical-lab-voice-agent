"""Check a workflow diagram (Mermaid flowchart) for what breaks it or hides a mistake, and print a
mermaid.live link that opens it as a picture.

Usage (from the project root):
    .venv/Scripts/python .claude/skills/workflow-diagram/scripts/check_diagram.py docs/flows/<file>.mmd

Exit code 0 when the diagram is OK, 1 when it has problems (each one printed). Needs only Python.
It reads the subset of Mermaid the skill writes: a `---` title block, `flowchart TD`, nodes `id["label"]`,
`id{"label"}`, `id((label))`, arrows `a --> b`, `a -->|text| b`, `a -- text --> b`, dotted `a -.-> b` and
`a -. text .-> b`, `%%` comments, classDef/class lines, and a `subgraph notes` of side notes (boxes that
are not steps, so they need no arrows). A side note outside it is placed with an invisible link,
`note ~~~ step` (it sits beside the step's own arrows in): the note needs no arrows either.
"""

from __future__ import annotations

import base64
import itertools
import json
import re
import sys
import zlib
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

ARROW = re.compile(r"\s*(--\s+[^>|]*?\s+-->|-\.\s+[^>|]*?\s+\.->|-->|==>|-\.->|---)\s*(?:\|([^|]*)\|)?\s*")
NODE = re.compile(r"^([A-Za-z_][\w-]*)\s*(?:([\[({]+)(.*?)([\])}]+))?(?::::\w+)?$")
SKIPPED = re.compile(r"^(?:classDef|class|style|linkStyle|click|direction)\b")
SUBGRAPH = re.compile(r"^subgraph\s+([\w-]+)")
NOTES = "notes"  # the subgraph of side notes
PLACED = re.compile(r"^([A-Za-z_][\w-]*)\s*~~~\s*([A-Za-z_][\w-]*)$")  # note ~~~ step: only places the note
HEADER = re.compile(r"^(?:flowchart|graph)\s+(TD|TB|LR|RL|BT)\b")
SPECIAL = re.compile(r"[()\[\]{}/:;|<>#&]")
QUESTION, ROUND = "{", "(("
END_IDS = {"stop", "finish", "done"}


@dataclass
class Node:
    id: str
    label: str | None = None
    shape: str = ""
    line: int = 0


@dataclass
class Diagram:
    nodes: dict[str, Node] = field(default_factory=dict)
    arrows: list[tuple[str, str, str | None, int]] = field(default_factory=list)  # from, to, text, line
    notes: set[str] = field(default_factory=set)  # boxes in the notes subgraph: not steps
    problems: list[str] = field(default_factory=list)
    header: bool = False


def parse(text: str) -> Diagram:
    diagram = Diagram()
    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), 0)
    if lines and lines[first].strip() == "---":  # the title block
        closing = next((i for i in range(first + 1, len(lines)) if lines[i].strip() == "---"), None)
        if closing is None:
            diagram.problems.append("the title block opened with --- is never closed")
        else:
            lines = [""] * (closing + 1) + lines[closing + 1 :]  # keep line numbers
    subgraphs: list[str] = []
    for number, raw in enumerate(lines, start=1):
        line = raw.strip().rstrip(";")
        if not line or line.startswith("%%"):
            continue
        if HEADER.match(line):
            diagram.header = True
            continue
        if found := SUBGRAPH.match(line):
            subgraphs.append(found.group(1))
            continue
        if line == "end":
            if subgraphs:
                subgraphs.pop()
            continue
        if SKIPPED.match(line):
            continue
        if placed := PLACED.match(line):
            diagram.notes.add(_node(diagram, placed.group(1), number) or placed.group(1))
            _node(diagram, placed.group(2), number)
            continue
        parts = ARROW.split(line)
        # re.split with two groups gives: node, arrow, text, node, arrow, text, node ...
        ids = [_node(diagram, part, number) for part in parts[0::3]]
        if NOTES in subgraphs:
            diagram.notes.update(node_id for node_id in ids if node_id)
        texts = parts[2::3]
        for index, (before, after) in enumerate(itertools.pairwise(ids)):
            if before and after:
                text_ = texts[index]
                arrow = parts[1::3][index]
                if text_ is None and arrow[:3] in ("-- ", "-. "):  # a -- text --> b, a -. text .-> b
                    text_ = arrow[2:-3].strip(" .")
                diagram.arrows.append((before, after, text_.strip() if text_ else None, number))
    if subgraphs:
        diagram.problems.append(f"subgraph '{subgraphs[-1]}' is never closed with 'end'")
    return diagram


def _node(diagram: Diagram, part: str, number: int) -> str | None:
    found = NODE.match(part.strip())
    if not found:
        diagram.problems.append(f"line {number}: cannot read {part.strip()!r} as a node")
        return None
    node_id, opening, label, _ = found.groups()
    if node_id == "end":
        diagram.problems.append(f"line {number}: 'end' is a Mermaid keyword; name the end node 'stop'")
    node = diagram.nodes.setdefault(node_id, Node(node_id, line=number))
    if opening:
        quoted = label.startswith('"') and label.endswith('"') and len(label) >= 2
        if not quoted and opening != ROUND and SPECIAL.search(label):
            diagram.problems.append(
                f"line {number}: put the label of '{node_id}' in double quotes (it has special characters)"
            )
        clean = label[1:-1] if quoted else label
        if '"' in clean:
            diagram.problems.append(
                f"line {number}: the label of '{node_id}' has a \" inside; use ' or #quot; instead"
            )
        if node.label is not None and (clean != node.label or opening != node.shape):
            diagram.problems.append(
                f"line {number}: '{node_id}' is defined again with another label or shape "
                f"(first on line {node.line})"
            )
        elif node.label is None:
            node.label, node.shape, node.line = clean, opening, number
    return node_id


def check(diagram: Diagram) -> list[str]:
    problems = list(diagram.problems)
    if not diagram.header:
        problems.append("no 'flowchart TD' line")
    if not diagram.nodes:
        return [*problems, "no nodes"]
    for node in diagram.nodes.values():
        if node.label is None:
            problems.append(f"'{node.id}' is used in an arrow but never given a label and a shape")
    outgoing: dict[str, list[tuple[str, str | None]]] = {}
    for before, after, text, _ in diagram.arrows:
        outgoing.setdefault(before, []).append((after, text))
    for node in diagram.nodes.values():
        out = outgoing.get(node.id, [])
        if node.shape == QUESTION:
            if len(out) < 2:
                problems.append(
                    f"question '{node.id}' has {len(out)} way(s) out; a question needs two or more"
                )
            for after, text in out:
                if not text:
                    problems.append(f"the arrow from question '{node.id}' to '{after}' has no answer text")
        elif not out and node.id not in END_IDS | diagram.notes and node.shape != ROUND:
            problems.append(f"'{node.id}' has no way on (a dead end)")
    start = "start" if "start" in diagram.nodes else next(iter(diagram.nodes))
    reached, queue = {start}, deque([start])
    while queue:
        for after, _ in outgoing.get(queue.popleft(), []):
            if after not in reached:
                reached.add(after)
                queue.append(after)
    for node in diagram.nodes.values():
        if node.id not in reached and node.id not in diagram.notes:
            problems.append(f"no arrow leads from the start to '{node.id}'")
    return problems


def live_link(text: str) -> str:
    """A mermaid.live link holding the diagram; the part after # is never sent to the server."""
    state = {
        "code": text,
        "mermaid": json.dumps({"theme": "default"}),
        "autoSync": True,
        "updateDiagram": True,
    }
    packed = zlib.compress(json.dumps(state).encode("utf-8"), 9)
    return "https://mermaid.live/edit#pako:" + base64.urlsafe_b64encode(packed).decode("ascii").rstrip("=")


def main(path: str) -> int:
    text = Path(path).read_text(encoding="utf-8")
    diagram = parse(text)
    problems = check(diagram)
    questions = sum(node.shape == QUESTION for node in diagram.nodes.values())
    print(f"{path}: {len(diagram.nodes)} nodes ({questions} questions), {len(diagram.arrows)} arrows")
    for problem in problems:
        print(f"  PROBLEM {problem}")
    print("OK" if not problems else f"{len(problems)} problem(s)")
    print(f"See it: {live_link(text)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
