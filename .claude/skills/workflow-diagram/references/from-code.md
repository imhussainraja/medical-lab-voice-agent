# Drawing the bot's workflow from its code

The bot's conversation is CLL's forms agent: one LiveKit agent that runs a "job" (a form) per kind of
request. All of it is in `src/cll_bot/adapters/livekit_agents/`. Read the files below in this order;
the code is the truth, CLAUDE.md only describes it and can be behind.

| Part of the call | Where |
|---|---|
| Greeting (fixed Urdu welcome, no LLM) | `cll/agent.py` `on_enter`, text in `cll/prompts/common.py` `WELCOME` |
| Tools offered at every turn: start a job, `test_info`, `transfer_to_human`, `end_call` | `cll/agent.py` (the `tools=[...]` list), `tools.py`, `cll/info.py` |
| Which jobs exist | `cll/conversation.py` `JOBS` |
| One job's steps, in order | `cll/jobs/<job>.py`, method `step()` |
| Steps shared by jobs (phone, patient, new patient) | `cll/jobs/shared.py` |
| Changing an answer (`change_detail`) and what it clears | `cll/agent.py` `_change_tool`, the job's `depends` |
| End of a job ("anything else?", or back to a job left half done) | `form_agent.py` `finish` |
| Lab data a step uses, and what happens when it fails | `cll/services/` (`caller.py` `_optional`: a failure gives an empty answer) |
| What the bot says at each step (Urdu examples) | `cll/prompts/<job>.py`, `cll/prompts/shared.py` |

## How code becomes boxes

`step()` is a chain of `if <answer> not in form: return <Step>`. Each such `if` is one box, in the order
of the chain: that order is the order of the call.

- **A box** is what the step asks or does, in plain English: "Ask for the booking's mobile number".
  Add the tool that takes the answer on a second line, so a developer can find it:
  `phone["Ask the booking's mobile number<br/>record_phone"]`.
- **An arrow to the next box** is the tool succeeding (`return await self.agent.next_step()`).
- **A question** comes from a branch inside a step or a tool:
  - a tool that refuses and asks again (`if not is_mobile(number): return NOT_MOBILE`) is a question
    with a "No" arrow back to the same box;
  - a step that picks its question from data (`if len(branches) > 1` asks, one branch is taken
    silently; `if 0 < len(names) <= NAMES_READ_OUT` reads names out, otherwise asks the name) is a
    question with one arrow per case;
  - a lab call that can fail (`services.free_times(...)` returning `None`) is a question "Lab system
    answered?" with the fallback path ("the team fixes the time").
- **Loops**: `change_detail` at the read-back is a "No" arrow from the confirm question back to the
  steps; `depends` says which answers it clears, so the arrow goes back to the earliest cleared step.
  `notes.append(...)` followed by `return await self.step(notes)` (e.g. no doctor free) is an arrow back
  to the step that is asked again.
- **Tools offered at every step** (`lasting_tools`, `add_tests`; the agent's `test_info`,
  `transfer_to_human`, `end_call`, the other jobs' start tools; `change_detail` once an answer is
  given) are not steps. Do not draw an arrow from every box: list them in the "Always offered" note.
- **The other notes** come from the code too: "Every value is checked in code" from the refusals in
  the tools (`enum_of` lists, `is_mobile`, `at_home`, `choose_time`'s free times), "Switching" from
  `form_agent.py` `switch` and `finish`, "Errors" from `services/` (`_optional` fallbacks, tries) and the
  conversation's `APOLOGY`.
- **Data boxes**: each read or write of a port in a step is a blue box at that point: `services.find_test`
  is Postgres `test`, `patients_on` / `saved_addresses` are Postgres `patients` / `patient_addresses`
  (or Fleet when `ADAPTER_PATIENTS=fleet`), `free_times` is Fleet `GET /Comunication/timeslots/`,
  `save` is Postgres `workflow_requests`. Name the adapter the container uses by default
  (`config/container.py`, `config/settings.py`).
- **Saving** (`self.services.save(...)`) is a box "Keep the booking, tell the reference", then
  `finish`: a box "Anything else?" with arrows to another job ("start_...") and to the end
  (`end_call`).
- **Start of a job**: from the greeting, an arrow labelled with the start tool (`start_home_sampling`)
  to the job's first box. A start tool that takes details said in the same breath
  (`start_home_sampling(tests=...)`) skips its step: show it as a second arrow, labelled
  "tests said at once", to the box after it.

One job per file. For the doctor appointment, `docs/flows/doctor_appointment.bot.mmd`. Draw the
patient and phone steps from `shared.py` inside each job's diagram where `step()` calls them, not as a
separate file: the reader wants one call in one picture.

## Check against the tests

`tests/unit/test_cll_<job>.py` and `tests/cll_calls.py` script whole calls (`START_HOME`, `CBC`,
`TO_READ_BACK`, `CONFIRM`): their turns are the happy path in order. If the diagram's main path does
not match the order of those turns, the diagram is wrong.
