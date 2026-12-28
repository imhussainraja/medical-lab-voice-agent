"""The workflow pages of the chat test screen (apps/flows.py): the home sampling diagrams and the design's
steps, read from docs/flows/."""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest

from cll_bot.apps import text_api
from cll_bot.apps.flows import FLOWS, parse

SMALL = """---
title: A small flow
---
%% a comment

flowchart TD
    start((Start)) --> want{"What does the<br/>caller want?"}
    want -->|Book: start_booking| ask

    ask["<b>Ask the number</b><br/><small><code>record_phone</code> · offered</small>"]
    ask --> ok{"A mobile<br/>number?"}
    ok -->|"Yes: record_phone"| save
    ok -. No, asked again .-> ask

    save["<b>Save</b><br/><small>Postgres <code>workflow_requests</code></small>"]
    save --> stop((End))

    subgraph notes ["Notes"]
        always["<b>Always offered</b><br/><small><code>end_call</code></small>"]
    end

    class ask step
    class save data
    class ok decide
"""


def test_a_flowchart_becomes_its_parts_steps_and_notes():
    flow = parse(SMALL)

    assert flow["title"] == "A small flow"
    opening, booking, shared = flow["sections"]
    assert opening["title"] == "Start" and [step["id"] for step in opening["steps"]] == ["start", "want"]
    assert booking["title"] == "Book: start_booking"  # the opening part's arrow into it names it
    assert [step["id"] for step in booking["steps"]] == ["ask", "ok"]
    assert shared["title"] == "Every request"  # no arrow from the opening part leads into it
    ask = booking["steps"][0]
    assert ask == {
        "id": "ask",
        "kind": "step",
        "title": "Ask the number",
        "detail": "record_phone · offered",
        "tools": ["record_phone"],
        "next": [{"label": "", "to": "ok", "title": "A mobile number?"}],
    }
    question = booking["steps"][1]
    assert question["kind"] == "decide"
    assert question["next"] == [
        {"label": "Yes: record_phone", "to": "save", "title": "Save"},
        {"label": "No, asked again", "to": "ask", "title": "Ask the number"},  # a dotted arrow's own text
    ]
    assert shared["steps"][0]["kind"] == "data" and shared["steps"][0]["tools"] == ["workflow_requests"]
    assert flow["notes"] == [{"title": "Always offered", "detail": "end_call", "tools": ["end_call"]}]
    assert flow["summary"] == []


PLACED = """flowchart TD
    start((Start)) --> greet["<b>Greeting</b>"]
    points["<b>Focus points: the flow in 2 points</b><br/><small><b>1</b> Book.<br/><b>2</b> Save.</small>"]
    points ~~~ greet
    greet -->|"1 · Book"| ask
    greet -->|"2 · Save"| save

    subgraph book ["1 · Book"]
        ask["<b>Ask</b>"]
        ask --> b2(("→ 2"))
    end

    subgraph saving ["2 · Save"]
        save["<b>Save</b>"]
    end

    class b2 jump
"""


def test_a_placed_box_is_the_flow_in_brief_and_a_numbered_circle_leads_to_its_part():
    flow = parse(PLACED)

    # The box placed beside the start (focus points, the user, 2026-12-07) is no step
    assert flow["summary"] == [{"title": "Focus points: the flow in 2 points", "points": ["Book.", "Save."]}]
    every = [step["id"] for section in flow["sections"] for step in section["steps"]]
    assert "points" not in every
    # A circle "→ 2" with no arrow out goes on in part 2 (an anchor on the steps page)
    jump = flow["sections"][1]["steps"][1]
    assert jump["next"] == [{"label": "", "to": "part-2", "title": "2 · Save"}]


def test_the_home_sampling_design_reads_as_its_requests_in_call_order():
    flow = parse((FLOWS / "home_sampling.design.mmd").read_text(encoding="utf-8"))

    titles = [section["title"] for section in flow["sections"]]
    # One column per request (the user, 2026-12-02, for a demo); listed by number though the file holds
    # Cancel first, for the picture's left-to-right order
    assert titles == [
        "Start",
        "1 · New booking",
        "2 · Update / add test / reschedule",
        "3 · Cancel",
        "4 · Read-back, payment and saving",
    ]
    jumps = [step for section in flow["sections"] for step in section["steps"] if step["kind"] == "jump"]
    assert "→ 2" in [jump["title"] for jump in jumps]  # a circle's quoted text, without its quotes
    booking = [step["id"] for step in flow["sections"][1]["steps"]]
    # The design's order: the name asked, matched, asked about or a new patient (the user, 2026-12-03)
    assert booking[:10] == [
        "bphone",
        "bnumber",
        "bpatient",
        "bmatch",
        "bfound",
        "bask",
        "basked",
        "bnotfound",
        "bregister",
        "bopenload",
    ]
    every = {step["id"] for section in flow["sections"] for step in section["steps"]}
    assert len(every) == sum(len(section["steps"]) for section in flow["sections"])  # each box once
    assert "Always offered" in [note["title"] for note in flow["notes"]]
    # The focus points (the user, 2026-12-07) come first, apart from the steps
    (brief,) = flow["summary"]
    assert brief["title"].startswith("Focus points") and len(brief["points"]) == 12 and "points" not in every
    # Columns 2 and 3 end in a circle to column 4 with no line: it still leads there
    for section in flow["sections"][2:4]:
        (to_four,) = [step for step in section["steps"] if step["title"] == "→ 4"]
        assert to_four["next"][0]["title"] == "4 · Read-back, payment and saving"


@pytest.fixture
async def http() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=text_api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_the_pages_and_the_diagrams_are_served(http):
    for page in ("/flows", "/flows/steps"):
        response = await http.get(page)
        assert response.status_code == 200 and "<html" in response.text
    for which in ("design", "bot"):
        body = (await http.get(f"/api/flows/{which}")).json()
        assert body["file"] == f"home_sampling.{which}.mmd" and "flowchart TD" in body["text"]
    steps = (await http.get("/api/steps")).json()
    assert steps["sections"][1]["title"] == "1 · New booking"


async def test_only_the_home_sampling_diagrams_are_served(http):
    response = await http.get("/api/flows/doctor")

    assert response.status_code == 404 and "design, bot" in response.json()["detail"]
