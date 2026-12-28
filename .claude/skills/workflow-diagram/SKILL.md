---
name: workflow-diagram
description: Draw a call workflow of the CLL bot (home sampling, doctor appointment, any new form) as a Mermaid flowchart in docs/flows/, from a picture of a flowchart (CLL's own diagrams), from a description in English or Roman Urdu, or from the bot's current code, then check it and give a mermaid.live link to see it. Also compares two such diagrams (CLL's design against what the bot does). Use it whenever the user wants a workflow, flow, flowchart, state or process diagram drawn, redrawn, updated, turned into text or compared, e.g. "diagram bnao", "is image ka diagram", "flow dikhao", "bot ka workflow kya hai", "is diagram se farq batao", even when they do not say Mermaid.
---

# Workflow diagrams

CLL (Anonymous Lab) designs each call workflow as a flowchart picture. We keep every workflow as Mermaid
text, one file per workflow in `docs/flows/`, because text lives in git (changes show in a diff), opens as
a picture in https://mermaid.live, and can be read by Claude and by people alike. A picture can only be
looked at.

Three kinds of file, so CLL's wish, our plan and the present never get mixed up:

| File | What it is |
|---|---|
| `docs/flows/<workflow>.mmd` | CLL's design: what the call should do (from their picture or words) |
| `docs/flows/<workflow>.design.mmd` | Our design for the bot: CLL's design plus the user's requirements, with the function tools to have |
| `docs/flows/<workflow>.bot.mmd` | What the bot does today, read from its code |

A **design** diagram (`.design.mmd`) shows the call as it should be, like the user's sample: every box
with its tools and data, and no "built" or "not built" marks (the user, 2026-12-01: "just the diagram").
Name each tool as it is in the code when it exists, and give new ones names in the same style
(`start_<request>`, `choose_<thing>`, `record_<thing>`, `confirm_<request>`). List every tool with its
arguments in a "Function tools" note. Every tool takes at least one argument: with none, the 4B model on
the Space wrote endless tabs after the tool's name and the request timed out (seen 2026-11-30).

`<workflow>` is short snake_case, as the job's key in code: `home_sampling`, `doctor_appointment`.

Draw the diagram and stop there. Changing the bot to follow a diagram is a separate step the user asks
for; the user's rule in this project is "do the asked step, then stop".

## 1. Read the source

**A picture (CLL's diagram).** Copy it faithfully: every box, every question, every arrow and every arrow
text, with the picture's own wording. Do not tidy it up, merge boxes, fix its logic or add steps you
think are missing: the diagram is CLL's design, and a silent change hides a decision that is theirs to
make. Note what looks odd (a dead end, a loop with no way out, two arrows that disagree) in your reply
instead. Read arrows carefully where lines cross; when an arrow's start or end is really unclear, say so
and pick the reading that the arrow texts support.

**A description** (often Roman Urdu, e.g. "pehle number, phir address, phir test"). Turn each thing the
bot asks or does into a box, each yes/no or choice into a question, and each "agar ... to ..." into
labelled arrows. Ask the user only about a gap that changes the shape (what happens on "no"?); fill
small gaps with the obvious path and list them in your reply.

**The bot's code.** Read `references/from-code.md` first: it says where each part of a call lives
(`src/cll_bot/adapters/livekit_agents/cll/`) and how code turns into boxes. Put the commit in the header
(`git rev-parse --short HEAD`) so the diagram says which code it shows; say if the working tree has
uncommitted changes.

## 2. Write the Mermaid

The house style is the user's sample diagram (2026-12-01): every box says **what happens** and, under
it, **which of the bot's tools or which data** does it, so one picture serves both the people who
design the call and the developer who builds it. Copy `assets/example_home_sampling.mmd` (CLL's home
sampling diagram in this style); its parts, in order:

```
---
title: Home Sampling · Unified Bot Conversation Flow (CLL's design, with the bot's tools and data)
---
%% <source: CLL's picture given <date> | the user's description, <date> | bot code at <commit>>
%% Open in https://mermaid.live to see the picture.

flowchart TD
    start((Start)) --> greet["<b>Bot greets the caller</b><br/><small>fixed Urdu welcome · <code>start_home_sampling</code></small>"]
    greet --> verify["<b>Verify mobile number and address</b><br/><small><code>record_phone</code></small>"]
    verify --> onnumber["<b>Load patients on the number</b><br/><small>Postgres <code>patients</code></small>"]
    onnumber --> verified{"Details verified?"}
    verified -->|Yes| tests[...]
    verified -->|No| reconfirm["<b>Reconfirm the number</b><br/><small><code>change_detail</code></small>"]
    reconfirm -.-> verify
    ...
    close --> stop((End))

    subgraph notes ["Notes"]
        always["<b>Always offered</b><br/><small>...</small>"]
        ...
    end

    classDef ... (copy all from the example)
    class greet,verify,tests step
    ...
```

Rules, each for a reason:

- **A title block** (`---` / `title:` / `---`) at the very top: the picture then carries its name.
- **Two lines per box**: `<b>what happens</b>`, then `<br/><small>` with the tools (`<code>tool</code>`,
  joined by ` · `) or the data. From a CLL picture the bold line is CLL's own wording, unchanged; the
  small line is ours. Look the tools up in the code (`references/from-code.md`); never guess a tool
  name. In CLL's design or the bot's present (not in a design), when nothing in the bot does the box
  yet, the small line says `not built` (and what it needs, if known: "needs the booking's status
  (Fleet)").
- **Data gets its own blue box** where the bot reads or writes it: the table (`Postgres <code>test</code>`)
  or the call (`Fleet <code>GET /Comunication/timeslots/</code>`), placed in the flow where it happens.
  Developers look for where data comes from; designers see where the call waits.
- **Colours say the kind**, with the `classDef` lines copied from the example: `step` green (the bot asks
  or does), `data` blue, `decide` purple (questions), `change` yellow (correcting, changing or falling
  back), `done` green with a thick border (the end result), `notbuilt` grey dashed, `note` light blue.
  Give every node a class in the `class` lines at the end of the file.
- **Going back is a dotted arrow** (`reconfirm -.-> verify`, with text `-. Choose alternate .-> slots`):
  the main path stays easy to follow, as in the sample.
- **Side notes** go in `subgraph notes ["Notes"]`, boxes with no arrows: "Always offered" (the tools on
  offer at every step), "Every value is checked in code" (what code refuses), "Switching" (another
  request mid-way), "Errors" (what happens when data or the LLM fails), and a "Colours" legend. They hold
  what is true at every step, so the flow does not need an arrow from every box.
- **Several requests in one diagram** (book, cancel, show) branch from one question ("What does the caller
  want?") with one arrow per start tool and one column each, joining again at a shared step such as
  the read-back.
- `flowchart TD` (top to bottom): CLL's pictures run top to bottom, so the text reads in the same order.
- Ids are short lowercase words naming the step (`verify`, `tests`, `payment`), unique in the file. They
  are what a diff and a conversation refer to. Never use `end` as an id: it is a Mermaid keyword and
  breaks the chart. Use `start` and `stop` for the start and the end.
- Shapes say what a node is: `id["..."]` a box, `id{"...?"}` a question that branches, `start((Start))`
  and `stop((End))` the start and the end.
- Put every label in double quotes, and never a `"` inside one (write `'` instead). Unquoted labels
  break on `(`, `)`, `/`, `:` and similar. Break long lines with `<br/>`: Mermaid does not wrap them.
- Every arrow out of a question carries its answer: `-->|Yes|`, `-->|No|`, `-->|Card|`; the tool that
  takes the answer can go with it (`-->|Yes: confirm_booking|`). Arrow text cannot hold `|`.
- Define a node with its label once, the first time it appears; later arrows use the bare id.
- Labels in English. CLL's diagrams are in English; when the source is Roman Urdu, write the label in
  English and keep a Roman Urdu phrase only where it is the bot's exact words.
- Group the lines in the order of the call, with a blank line between parts. It reads like the call.
- No patient data: no real names, phone numbers or addresses in a diagram. It goes into git.

## 3. Check it and show it

Run the checker from the project root (Python only, no internet):

```
.venv/Scripts/python .claude/skills/workflow-diagram/scripts/check_diagram.py docs/flows/<file>.mmd
```

It refuses what breaks or hides a mistake: an arrow to a node never given a label, an unquoted label with
special characters or a `"` inside a label, the `end` id, a question with fewer than two arrows or an
arrow out of a question with no answer text, a step no arrow reaches from the start, a step with no way
on (other than the end), a node defined twice with two labels, a title block or subgraph left open.
Boxes in `subgraph notes` need no arrows. Fix and run again until it says OK. A dead end that is really
in CLL's picture is the one thing not to fix: leave it, and tell the user.

The checker cannot see the picture. HTML in labels (`<b>`, `<small>`, `<code>`) is drawn by mermaid.live;
ask the user to open the link and say if anything looks wrong.

It also prints a mermaid.live link. Give it to the user: it opens the picture in the browser, and the
diagram text travels only in the link's `#` part, which the browser does not send to the server.

## 4. Comparing two diagrams

When the user asks how the bot differs from CLL's diagram, compare `<workflow>.mmd` with
`<workflow>.bot.mmd` (draw the missing one first). Go box by box through CLL's diagram in call order and
give a table:

| CLL's box | In the bot | Where / what is missing |
|---|---|---|
| Share standard fee and check discount | part: the fee, no discount | `add_tests` tells the rate |

with built, part or not built, then the order differences, then what the bot does that the diagram does
not show. Name the code (`jobs/home_sampling.py`, the tool) so the user can find it. What blocks a box
that is not built (data or an API from CLL or Fleet) is worth one line each.

## Reply to the user

The user reads short, simple replies (Roman Urdu or simple English, as they write). Say which file you
wrote, give the mermaid.live link, and list in a few lines anything you guessed, anything odd in the
source, and, when drawn from code, the commit. Do not paste the whole diagram text into the reply unless
asked; the file and the link are the diagram.
