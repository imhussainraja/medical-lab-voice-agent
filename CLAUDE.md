# CLL AgenticBot

Urdu / Roman Urdu voice bot for Anonymous Lab's call center. Calls come from softphones into a self-hosted LiveKit
SIP service; one agent per call runs VAD, STT, the conversation and TTS.

Read these before changing anything:
- [docs/plan.md](docs/plan.md): the full plan (sections 0 to 17). Some parts are overridden by the decisions below.
- [docs/architecture.md](docs/architecture.md): ports and adapters, the dependency rules.
- [README.md](README.md): setup, run and check commands.
- [.github/agents/](.github/agents/) and [.github/skills/](.github/skills/): per-module agents, LiveKit, SIP,
  STT/TTS and Jev know-how, with tested protocols. `livekit-multi-agent-handoff` covers the restaurant example.

## Working with the user
- Explain in simple English (the user, 2026-11-27; was Roman Urdu), short and to the point, without high-level
  jargon. Code, comments and docs stay in English.
- Code must be reusable and follow standards, with no repetition. When a second use appears, extract the shared
  part (see `ingest/_csv.py`, `adapters/postgres/_sql.py`, `adapters/postgres/_table.py` (`TableWriter`),
  `PostgresAdapter` in `adapters/postgres/database.py`, `adapters/fleet/http.py` and `service.py`,
  `adapters/livekit_agents/conversation.py` and `tools.py`).
- Do the asked step, then stop. Do not start the next module unasked.

## Decisions that override the plan
- **No Asterisk.** Softphones (MicroSIP) call LiveKit SIP directly on `HOST_IP:5080`, number `1000`. No PBX.
- **LLM-driven conversation on the forms design (the user, 2026-11-23).** CLL's home sampling and doctor
  appointment run on LiveKit Agents behind the `Conversation` port as one forms agent
  (`ADAPTER_CONVERSATION=cll_forms`), on the real data (Postgres doctors and tests, Postgres patients and addresses
  (our copy of Fleet's data since 2026-11-27), Fleet free times; bookings in the request store). The user compared five designs on the Space and chose this
  one; the others were deleted (see "Designs compared" below). The old engine (router, policy, workflow
  runner, templates, rephraser, `workflows/`) was deleted on 2026-11-19; it is in git history (commit
  `d083dab`) if parts are wanted back.
- **The agents' LLM is Qwen3.5-4B on vLLM in the private HF Space `your-org/cll-llm-vllm`** (L4; on T4 small
  since 2026-11-23, the user's choice; `deploy/hf_vllm`,
  `LLM_*` in `.env`; the Space was set up on 2026-11-17 for the old engine's intent model). GPT-6 Luna is no
  longer used.
- **Language (the user, 2026-11-20):** the caller speaks Roman Urdu and the bot answers in Urdu script
  (Nastaliq). Instructions and tool results stay in English; tool values are in English letters.
- **Jev:** waiting on its URL, request format and auth; its place in the LLM-driven design is to be decided.
- **Fresh build.** The old `voicebot/` prototype is not used. Plan references to its files are history.
- **Hosted endpoints, no custom STT/TTS models:**
  - STT: Qwen3-ASR over WebSocket realtime, now a private HF Space (`STT_URL`, `STT_TOKEN`).
  - TTS: Hosted Urdu TTS (Zonos), private HF Space `your-org/zonos3-tts`, over WebSocket (`TTS_ZONOS_*`);
    OmniVoice (`TTS_URL`, `ADAPTER_TTS=omnivoice`) before 2026-12-22.
- **Every module is independent** and replaceable behind a port: LiveKit, Postgres, RAG, Jev, STT, TTS, Fleet, the
  conversation. Only `config/container.py` and `apps/` name concrete adapters. `lint-imports` enforces this.
- **Source data is stored exactly as delivered.** No cleaning, trimming or merging when loading CSVs. Structuring
  (plan 7.1) is a later, separate step.
- **Business APIs are Fleet** (Anonymous Lab's system). Fleet's patient search replaces the plan's Rust
  caller-details lookup (T3).

## Conventions
- Python 3.13 venv via uv; run tools as `.venv/Scripts/<tool>` (Windows).
- All settings come from one root `.env` (Python, scripts and docker compose). `.env` is gitignored and holds real
  secrets. `.env.example` is committed and must only ever have placeholders. Check that a secret did not land in
  `.env.example` before committing.
- Config dataclasses use `from_env()` with `core/env.py` helpers. Secrets use `field(repr=False)`.
- Every adapter has `from_env()` and `close()`. Every outside failure becomes `core.errors.EndpointError`.
- Error messages and logs never contain phone numbers or patient data. Fleet errors show the path template,
  e.g. `/services/searchpatient/{phone}`. A failed agent turn logs only the exception's type.
- Never look up phone numbers the user did not give. Patient data is PII.
- Postgres: libpq env vars (`PG*`); SQL migrations in `adapters/postgres/migrations/` are applied once each by
  `scripts/migrate.py`. Do not edit a migration once it has been committed; add a new one.
- Tests: `pytest` (asyncio auto mode). Unit tests use fake servers (`ws_server` fixture, `httpx.MockTransport`;
  for the agents' LLM, `tests/scripted_llm.py`: scripted text and tool-call answers, streamed like OpenAI).
  Postgres integration tests skip when the DB is down. Tests that wipe a whole table use the `isolated_database`
  fixture, which uses a throwaway schema.
- Before finishing: `.venv/Scripts/pytest`, `ruff check src scripts tests`, `ruff format src scripts tests`,
  `lint-imports`.

## Gotchas found the hard way
- **Fleet:**
  - Cloudflare blocks Python's default `urllib` user agent. The client sends `cll-bot/0.1`.
  - Phone numbers must be local `03XXXXXXXXX`. `92...` returns `[]`, so use `core/phone.to_local_number`.
  - Services differ in key style: patient search is camelCase (`fhname` is the odd one out), patient address is
    snake_case, time slots take a camelCase query (`dateTime`). Set it per `Endpoint` with `wire_case`.
  - The path is spelled `Comunication`, with one "m". Keep it.
  - Time slots: only the date of `dateTime` counts. Today's past times are left out.
  - Missing or expired token gives `401 Token has expired or been revoked` (text/plain).
- **LiveKit Agents (1.8.10):**
  - Files that define tools have no `from __future__ import annotations`: LiveKit reads type hints at runtime,
    and the enum lists of tools built in a method are local variables.
  - `Instructions(common, audio=, text=)`: the healthcare example on LiveKit's main branch passes whole strings
    as `common` and `text`, which would double them up on 1.8.
  - `session.run()` returns while an `AgentTask` waits for the caller (LiveKit stops watching the tool that
    awaits it), so a task can span turns. Nested runs are refused: one turn at a time per call (a lock).
  - When a `TaskGroup` ends inside a tool, the run ends before the tool carries on (the group's summary, the
    tool's replies, the next task's question come after it). A turn therefore waits until the agent is idle
    (`conversation.py` `_settle`), not only for the run.
  - Raising from a `TaskGroup`'s `on_task_completed` callback (the example's `ProfileFound`) freezes the tool
    that awaits the group: nothing more is said and the next task never starts. Use two groups and check
    between them.
  - `update_tools` inside a tool takes effect from the caller's next turn: the reply right after the tool is
    still offered the old tools (`FormAgent.stale` refuses a step tool whose step is over).
  - A task awaited in a tool of another task pauses that task (a stack) and resumes it after; a resumed task's
    `on_enter` does not run again, so it does not ask its question by itself. When a task ends, its chat is
    merged into the one that awaited it without tool calls or outputs: the outer agent sees what the caller
    asked, not that a tool already handled it.
  - Two tools with one name in an agent raise `ValueError: duplicate function name`.
  - A plugin (`livekit.plugins.openai`, the agents' LLM) imported for the first time inside a call's
    job raises `Plugins must be registered on the main thread`: the voice worker loads its ports'
    adapters at start-up (`Container.load`, `apps/voice_worker.py` `PORTS`).
  - `GetCreditCardTask(tools=)` gives the tools only to itself, not to its card steps (which do the talking).
  - Nothing in the session shows an LLM request made outside a reply (a `TaskGroup` summing up), so `AgentLlm`
    counts requests in its HTTP transport. The OpenAI client stops reading at `data: [DONE]` and does not close
    the response: the count drops at that marker; a body already read whole (`httpx.ByteStream`) counts as done.
- **Qwen3.5's chat template** refuses a system message anywhere but first ("System message must be at the
  beginning") and a chat without a user message ("No user query found in messages"). LiveKit sends both
  (instructions for one reply, notes added to a task's chat, the greeting). `model.py` `system_first()` sends
  every later system message as a user message marked `[Instruction, not said by the user]`.
  - A reply cap (`max_completion_tokens=150`) made the 4B model press tools again and again
    (`transfer_to_human` six times a turn) and reply empty in 7 of 8 turns; the same call without it went
    clean (2026-11-23). Keep replies short through the prompt and the step texts, not a cap.
  - Examples in the instructions that ask a step's question ('مریض کا پورا نام بتا دیجیے') or claim
    an action ('میں نے نوٹ کر لیا ہے', 'آپ کی بکنگ ہو گئی ہے'), or a rule "start each reply with
    جی", made the model press no tool for a whole call: it asked the questions itself and said "noted"
    (2026-11-26). Step questions belong only in the tools' results; the manner says "call the tool
    first; then, when you speak, be warm".
  - The first run of a call has a handoff event from nobody to the first agent.
  - `EndCallTool` and `WarmTransferTask` need a room or SIP; the port's own `end_call` / `transfer_to_human`
    tools (`adapters/livekit_agents/tools.py`) ask for control events instead.
- **LiveKit's UDP ports are 52000-52100** (2026-12-07; were 50000-50100): Microsoft Teams (50000-50059)
  and AnyDesk took ports there, and LiveKit then failed to start (`ports are not available`) or, after a
  Docker restart, ran with no port published (the worker's "Cannot connect to host localhost:7880").
  `docker ps` must show `0.0.0.0:7880` for `cll-bot-livekit-1`.
- **YAML:** quote clock times (`"14:30"`): PyYAML reads `14:30` as a base-60 number.
- **pydantic:** `TypeAdapter(config=...)` is refused for a bare dataclass. Keys are renamed by `rename_keys` instead
  of using aliases. A model field named like its type (`time: time`) needs the type imported under another name.
- **CSV encodings differ:** the test list is a cp1252 Excel export; the doctor file is UTF-8 with a BOM. The
  loader reads a file with a UTF-8 BOM as UTF-8 and any other as cp1252 (`--encoding` overrides).
- **Table `test`:** column `"when"` is a reserved word, so quote it in SQL. `id` is the integer primary key. Row
  order from the CSV is not kept.
- **STT HF Space** answers HTTP 404 without `Authorization: Bearer <HF token>`.
- **Bash heredocs** with nested quotes sometimes break in this environment, and they turn `\n` inside Python
  strings into real line breaks. Write a script file and run it instead.
- **`\u` escapes:** the file tools and heredocs turn a written `\u2013` into the real character. To
  write the escape itself, build it with `chr(92)` in a script file.
- **Scripts run from inside `.venv/Lib/site-packages/livekit/agents`** pick up its `types.py` instead of the
  standard library's: run Python from the project root, or with `-I`.
- **pydantic is a core dependency** (YAML seed validation); the extras do not list it.

## Current state (2026-11-23)
Built and verified:
- **Infrastructure:**
  - Docker: LiveKit server, SIP (:5080), Redis, Postgres + pgvector.
  - SIP trunk `softphone-inbound` (number 1000) and dispatch rule `room-per-caller` (agent `cll-bot`), made by
    `scripts/setup_sip.py`.
- **Voice worker** (`apps/voice_worker.py`): registers as `cll-bot`. Silero VAD, then STT, then the `Conversation`
  port, then TTS. Control events (transfer, hangup) are only logged. With `cll_forms` on a phone call: not
  tried yet.
- **TTS (2026-12-22, the user: OmniVoice off, the new one on):** `adapters/tts_zonos` `ZonosTTS` is the default
  (`ADAPTER_TTS=zonos`): one WebSocket per call (`speak` / `start` / PCM / `done`, `cancel` when the caller cuts
  in: `PortTTS` closes the line's generator with `aclosing`; frames of a cancelled line are skipped), headers
  `Authorization: Bearer HF_TOKEN` (the user, 2026-12-22: the shared HF token) and `X-API-Key: TTS_ZONOS_API_KEY`, a stale kept connection opened
  again once, code 4401 named as a wrong key. Urdu script in. The port now has `close()` (the worker closes
  the TTS when the call ends). Tried live 2026-12-22 (`scripts/ping_endpoints.py tts`): first audio about 1.4 s
  on a new connection (the handshake), about 0.36 s for a later line on the same one. Not yet on a call. Without `sample_rate` in `speak` the Space speaks at 44100 Hz, so
  each `speak` sends `TTS_ZONOS_SAMPLE_RATE` (16000; tried live 2026-12-22). The Space sleeps after an hour
  (sleep 3600) and once failed to start ("Scheduling failure: unable to schedule", L4). OmniVoice: about
  2.5 to 3.5 s to first audio.
- **STT:**
  - Protocol tested 2026-11-03 on the old local server (about 1.5 s).
  - The new HF Space works with the token but is slower (about 3.5 s warm, 7 s cold) and got brand and number words
    wrong on synthetic audio.
- **Postgres data:**
  - `doctors`: 94 doctors in one table, only the 14 source columns (no id, row number or block title).
    Replaced the two `doctor_directory` tables on 2026-11-04 (migration `0004_doctors`).
  - `test`: 2417 rows.
  - Both are loaded as-is with `scripts/load_data.py` and matched cell by cell against the CSVs.
  - `patients` (migration `0008_patients`, 2026-11-27, the user: Fleet's data in our Postgres instead of calling
    Fleet; later the user decides Fleet or the database): Fleet's patient search JSON as delivered, columns =
    `Patient` fields. `ingest/patients.py` (Fleet's keys, unknown keys refused), port `PatientWriter`
    (`patient_records`, adapter `PostgresPatients`), `load_data.py patients data/raw/patients.json` (replaces the
    table). Loaded: 2 patients on 03009999999: the user's own (from their Postman call) and "Haris" (added by
    hand at the user's word: id 1, patient number `1001-26-1` and the other fields are dummy data, e.g. Haris
    Ali, 22, male, same center as the user).
  - `patient_addresses` (migration `0009`, 2026-11-27): Fleet's saved-address answer as delivered plus `mobile`
    (Fleet's answer has no number; key `(mobile, id)`), model `SavedAddress(PatientAddress)`. The file maps
    `"03XXXXXXXXX"` to Fleet's list (`ingest/patient_addresses.py`; shared JSON parts in `ingest/_json.py`),
    port `PatientAddressWriter` (`patient_addresses`), `load_data.py patient_addresses
    data/raw/patient_addresses.json`. Fleet gave no address that day; loaded by hand at the user's word: id 1
    "A Mall, Main Road, Lahore" on 03009999999, at 31.5, 74.3 (Waze's position
    for A Mall, rounded to about 100 m).
  - **The bot reads both from Postgres** (2026-11-27, the user: no Fleet calls for patient search and saved
    addresses; only time slots call Fleet): `PostgresPatientLookup` (`adapters/postgres/patients.py`) is the
    `patients` port's default (`ADAPTER_PATIENTS=postgres`; `fleet` still works). Same port, so `caller.py`
    is unchanged: a failing query is an `EndpointError` without the number (`DB_ERRORS` now shared in
    `database.py`), the number is taken in any form (`to_local_number`), rows in id order. Checked for
    03009999999: Haris and the user, and the A Mall address. Fleet's time slots answered HTTP 525
    (Cloudflare SSL handshake failed) that day; `scripts/find_patient.py` stops on such an error.
  - **The number comes before the patient (2026-11-27, the user)**: home sampling is tests -> phone ->
    patient -> address -> ...; doctor is ... go-ahead -> phone -> patient. The patients, a new patient and
    the saved addresses all belong to the **booking's number** (`shared.booking_number`, `form["phone"]`),
    not the caller's; cached per number (`patients:<n>`, `addresses:<n>`). `PATIENT_DEPENDS`: a new number
    clears the patient (and in home sampling the address and time). The user chose to read out the saved
    addresses of any number the caller gives (option a); open: a caller can hear another number's
    addresses. Patient names are no longer read out (2026-12-03).
  - **New addresses are saved too (2026-11-27, the user):** `record_new_address` saves the address in
    `patient_addresses` against the booking's number at once (port `add_address`, `Caller.add_address`,
    `lab_failed` "adding the address" on a failure, the booking goes on), and it is offered as saved for
    the rest of the call; the booking keeps its id. Migration `0012`: `added_by_bot`, id = highest + 1
    (the shared `Adding` in `adapters/postgres/patients.py`, used for patients too), `created`/`modified`
    now, **no map position** (nothing turns an address into one), so its time is fixed by the team. A
    reload keeps them. Fleet's `add_address` raises.
  - **The patient step (2026-12-03, the user; was: 1 to 3 names read out)** (`jobs/shared.py`): the name
    is asked and the names on the number are never read out nor told to the LLM. `record_patient` matches
    it (`caller.py` `match_name`): the full name, or the first name of one patient (case, spacing, dots
    aside) is that patient; the first name of several asks the full name (`ASK_FULL_NAME`, form key
    `patient_full_name`); else the closest name whose every word said is near one of its words
    (`core.text.closeness` >= `NAME_MATCH` 0.65: "aly"/"ali" 0.67, "ali"/"amir" 0.57; the last name alone
    too) is asked about (`is_it_for`, `confirm_patient(answer)` 'yes'/'no', form key `patient_guess`); no
    match, or a no: "not on the number, a new patient or the name again?" (`NOT_ON_NUMBER`; tools
    `record_new_patient`, `record_patient`). Same in home sampling, an update and the doctor. On the Space
    (2026-12-03, caller 03009999999, one patient on it): first name, a misspelling + "g", the last name +
    "nahi", a new name, and "nahi, naye mareez hain" all went right once the close-name step offered only
    `confirm_patient` (with `record_patient` too, a "nahi" pressed `record_patient` with the old name);
    "mere liye" asks the name (`ASK_NAME`, `NO_NAME` without saying why). Open: "mera apna test hai" was
    sent as `record_patient('Caller')`, a made-up name. Then a registered
    one is kept as registered (`patient_details` = "registered") and the booking goes on; a new one is asked
    age and gender (`record_new_patient(age, gender)`, 0 to 120), then registered on the
    number with the port's `add_patient(phone, NewPatient)` (`Caller.add_patient`; only on a mobile number;
    a failure is a `lab_failed` "adding the patient" and the booking goes on). Jobs ask the patient until
    `shared.patient_done` (`patient_details` set); `PATIENT_DEPENDS`: changing the patient clears it.
  - **New patients go in the same table** (the user: no separate one; migrations `0010`, `0011`): marked
    `added_by_bot`; id = highest + 1 (under `LOCK TABLE ... SHARE ROW EXCLUSIVE`, so calls at once never
    share one), patient number `1001-<yy>-<id>`, location 1001 and center "Lahore:- HEAD OFFICE:10-Main
    Road," (the user's own record), `age_sex` "25 Y(s)/ Female ", birth date reckoned from the age, sex code
    male 1, **female 2 (a guess: ask the Fleet team)**, first word = first name, rest = last name. Risk the
    user accepted: Fleet may later give the same id to someone else. A reload of Fleet's data keeps them
    (`TableWriter.replaced`). Fleet's `add_patient` raises (no registration API known). A patient added
    stays even if the caller changes the name later or hangs up. The user's chat test with the first version
    left "Usman" (id -1, `BOT-1`); deleted at the user's word on 2026-11-27. Their next chat test added
    "Usman" as 20210002 / `1001-26-20210002` on 03009999999 (the new ids work).
- **Final design implemented (2026-12-01, the user; tests only, not yet run on the Space):**
  `docs/flows/home_sampling.design.mmd` and `doctor_appointment.design.mmd` (their `%% Decisions` header
  holds the user's choices); the code drawn back as `*.bot.mmd`. **Follow the design exactly** (the user,
  2026-12-01: "is design se nahi hatna"): the code's own choices were undone, the original designs
  kept; design and bot now match box by box (only the notes add what code checks). Where the older notes below disagree
  (order tests first, read-back without the address, tools without arguments), this wins.
  - Jobs (`conversation.JOBS`): `HomeSampling` (number, patient, address, tests, discount card, amount,
    day, time, read-back, `confirm_booking(caller_said)`, `choose_payment`, `record_remark`, time
    re-checked with Fleet just before saving), `UpdateBooking` (subclass: number, the number's bookings,
    `choose_booking`, what to change, a test change asks the card and payment again; same reference),
    `CancelBooking` (read-back, `confirm_cancel`, status cancelled), `DoctorAppointment`.
    `jobs/existing.py`: finding the booking, the 2-hour rule (`NOTICE`; a team-fixed time counts from the
    day's start), with `state.clock`.
  - Every tool takes an argument (`transfer_to_human(reason)`, `end_call(reason)`, `stop_request(reason)`,
    required start-tool arguments); a test checks the offered tools.
  - Tests are checked for the patient's gender (`test_gender_translation`; registered patients from
    Fleet's sex code 1/2 or `age_sex`). Discount cards: `services/discounts.py`, empty list (every card
    gives the standard fee). A changed booking's last test cannot be removed: open, the user will decide.
  - On a switch, the number, patient and address already given are carried over into the new request
    (`Job.carries`, `shared.carried_over`, `CllFormsAgent.switch`) and the caller is asked to keep or
    change them (change_detail); a doctor appointment with both carried saves right after the go-ahead.
    No time free and no other day wanted: goodbye (`end_call`). Patients and saved addresses load as
    soon as the number is known. A change with no booking to change: the new booking for its tests
    takes the number and asks no patient (`patient_details` "not asked", `state.patient_not_asked`).
  - Checked by two agents that read only the code (2026-12-01; their drawings are the `*.bot.mmd`); six
    gaps then fixed to the design: tests changed after the yes read the booking back again; a change's
    change_detail takes only phone, patient, address, day, time; the patient is skipped only for a new
    booking started with tests after a change found none; tests named with the start tool wait for the
    tests step (`tests_said`); a doctor on leave asks which doctor again with that step's tools; another
    doctor or specialty asks the go-ahead again (`DoctorAppointment._clear`). Left as they are (the design
    says nothing; the user to decide): a team-fixed time counts from 00:00 for the 2-hour rule; a failing
    booking store sounds like "no booking"; an unchangeable reference falls to the only other booking; no
    fallback when the test or doctor list fails; a changed booking's patient and address are not carried.
  - Request store: `find_open`, `update`, `cancel`; migration `0013` adds `status` and `updated_at`.
    A failed save is reported (`lab_failed`, `kept=` the booking) and the caller told the team will call.
- **Conversation: LiveKit Agents (`adapters/livekit_agents/`), CLL's forms agent (`ADAPTER_CONVERSATION=cll_forms`,
  the default):**
  - `conversation.py` `AgentConversation`: the `Conversation` port. One text-only `AgentSession` per call (no room,
    audio or speech models). `start_call` runs the first agent's `on_enter` (`session.start(capture_run=True)`),
    a turn is `session.run(user_input=...)` and then a wait until the agent is idle: listening, nothing being
    said, no LLM request open, for `AGENT_SETTLE_S` (0.4 s; at most `AGENT_MAX_TURN_S`). The reply is every
    assistant message of the turn, one per line. Events come from the session (`conversation_item_added`,
    `tool_execution_updated`, `function_tools_executed`, `agent_state_changed`); listeners get `start`, `caller`,
    `tool_call`, `tool_output`, `handoff`, `bot` (agent, turn_ms, control events, state summary, `private`),
    `error`, `end`. An LLM failure gives `APOLOGY` only when nothing was said. The container adds the call log
    and the live call feed as listeners and closes them with it.
  - `state.py` `CallState`, `tools.py` (`transfer_to_human`, `end_call_tool()`: control events), `model.py`
    `AgentLlm` (`SystemFirstLLM`: LiveKit's OpenAI plugin with `system_first()`; `CountingTransport`; thinking
    off, `parallel_tool_calls=False`), `config.py` (`AgentLlmConfig`: `LLM_*`; `TurnConfig`: `AGENT_*`).
  - `AgentConversation.from_env(**ports)` calls the class's `with_llm(model, turns, **ports)`; the tests build
    the conversation with it. `CallState.call_id` is set when a call starts.
  - `form_agent.py` `FormAgent(jobs=, start_tools=)` + `Step(say, tools)`: the forms mechanics, public for
    the jobs (`state`, `form`, `switch(job, first=)`, `next_step`, `offer`, `stale`, `finish`; hooks `_step`,
    `_progress`). Pressing an open job's start tool again is refused ("already open: do not call it again").
  - `cll/` (split by form on 2026-11-24, the user: one file held both jobs; the LLM requests of every test
    were compared before and after and are identical). `cll/__init__.py` has the map. A new form is a module
    in `jobs/`, its wording in `prompts/` and one entry in `conversation.JOBS`:
    - `conversation.py` `CllFormsConversation` (`needs` the four ports; the container builds them), `JOBS`.
    - `agent.py` `CllFormsAgent(jobs)`: knows only the list; `instructions(jobs)` is built from each job's
      `offered`, `service`, `wanted` and `start_tool`; start tools in name order; `cached`, `remember`,
      `job_tools` (the job's `lasting_tools` + `change_detail`, which clears the job's `depends`); `new_call`.
    - `state.py` `CllFormsState` (forms, active, told, services via `for_call`).
    - `jobs/base.py` `Job` (key, title, offered, wanted, service, start_tool, answers, depends, booking;
      `start()`, `step(notes)`, `lasting_tools()`, `shown()`), `enum_of`; `jobs/shared.py` the patient and
      phone steps; `jobs/home_sampling/` `HomeSampling` (a folder since 2026-12-08, the user: one file
      per part of the design, `open_bookings`, `address`, `tests`, `amount`, `visit`, `closing`, as
      mixins; `__init__.py` holds the step order; the LLM requests of every unit test were the same
      before and after); `jobs/doctor/` `DoctorAppointment` (the same, the same day: `which_doctor`,
      `branch_and_doctor`, `closing`).
    - `prompts/common.py` (`lab(offered)` with the Urdu name, MANNER (polite help desk, own words, no second
      greeting, Urdu words to use; the user, 2026-11-24: explain the bot at the start instead of fixed
      sentences), URDU script rule, SHORT, SPOKEN, GUARDRAILS, WELCOME, `example`, Urdu weekdays and months, `urdu_time`,
      `urdu_day`, `clock`, `resolve_note`, prices); `prompts/shared.py` (`ask_patient`, `ask_phone`,
      `is_name` (refuses templates such as `[Patient's full name]`), `own_number`, `NOT_MOBILE`, `NO_NAME`);
      `prompts/home_sampling.py` and `prompts/doctor.py` (each job's TITLE, OFFERED, WANTED, SERVICE (home
      sampling: the lab's rider takes the sample, never the caller) and Urdu examples).
    - `services/` `CllServices(LabTests, Doctors, Caller, Bookings)`: `lab_tests.py`, `doctors.py` (not on
      leave), `caller.py` (Fleet: patients and saved addresses on the number, free times; a failing Fleet
      gives empty answers; each failure is a `lab_failed` event (what, reason, retrying) on the screens
      through `for_call` and `CallState.tell`; saved addresses are tried twice, `ADDRESS_TRIES`), `bookings.py`.
  - The jobs (2026-11-20): home sampling (tests, patient, phone, address,
    day, time, read-back, `confirm_booking`, saved) and doctor appointment (specialty or doctor by name, branch
    when several, doctor with fees, details, `confirm_doctor`, patient, phone, saved; the team calls back).
    `start_home_sampling(tests=)` and `start_doctor_appointment(doctor_or_specialty=)` take what the caller
    said in the same breath (new tools reach the LLM only on the next turn). Every step's text ends "When the
    caller answers, call <tool>". `change_detail` clears an answer and those depending on it; `add_tests`
    stays offered in home sampling. Fleet down or a new address: the team fixes the time.
    Tool descriptions teach Roman Urdu (the user, 2026-11-24: fix the LLM through its instructions, not
    more code): `choose_time` ("dopahar 1 baje" is 1:00 PM, saarhe/sawa/paune; it had picked 7:00 AM),
    `choose_day` (aaj/kal/parso, Urdu weekdays; ask when the words disagree), `record_patient` (a
    person's name, never a test's; it had taken "lipid profile"; `ask_patient` as the example question),
    `record_phone` (only a clear number or a clear yes to the caller's own), `record_new_address` (only an
    address just said).
    Every step ends with an Urdu example (`common.example`, "Say it plainly, e.g. '...'"; the user,
    2026-11-24), with the call's values: home sampling `ASK_TEST`, `ask_patient(FOR_TEST)`, `ask_phone`,
    `ask_saved_address`, `ASK_NEW_ADDRESS`, `ASK_DAY`, `read_back`, `booked`; doctor `ASK_DOCTOR`,
    `ask_branch`, `ask_doctor` (with fees), `ask_go_ahead`, `ask_patient(FOR_APPOINTMENT)`, `ask_phone`,
    `passed_on`.
    Short replies (the user, 2026-11-23): `common.SHORT` (two short sentences, about 20 words, no lists, do
    not repeat the caller) in the output rules and again at the end of the instructions; the step texts give less to
    say: days and specialties only "for the tool" (not read out), free times from the first to the last (`visit_times`,
    the user, 2026-11-24), with the Urdu sentence to say exactly ("ہمارا عملہ ... آپ کے گھر آ سکتا ہے": the
    model had told the caller to come, and mistranslated clock times; `urdu_time` gives رات/صبح/دوپہر/شام);
    two times or fewer are named; `choose_time` refuses a time not free with the `nearest_times`), 3
    doctors with fees
    (`SHOWN_DOCTORS`, the rest on request), a read-back of tests, total, day and time only, Fleet's names
    not read out. On the Space (T4): median 18 words a reply, longest 30 (before: 24.5 and 35 to 51).
  - Tests (scripted LLM, `tests/scripted_llm.py`, `tests/agent_calls.py`: `script`, `run`, `outputs`; fixture
    `make`, by default the forms conversation on `tests/cll_fakes.py`): `test_livekit_agents.py` (the port's
    own behaviour: greeting, end call, transfer, a failing LLM, closing); CLL (`tests/cll_calls.py`: scripted
    turns and `made`): `test_cll_forms_agent.py` (instructions, switching and back, details with the start
    tool, change_detail), `test_cll_home_sampling.py` (incl. Fleet down), `test_cll_doctor.py`,
    `test_cll_prompts.py`. `tool("x", name=...)`: the tool name is positional-only.
  - Real runs of `cll_forms` on the Space (2026-11-20, caller 03009999999, which the user gave for Fleet tests):
    first runs went wrong (greeting in Hindi/Devanagari script; the model pressed `start_home_sampling` 5 times a
    turn and replied nothing; after a timed-out first turn it stopped calling tools and claimed things were
    saved). After the fixes above: a booking at a new address (team fixes the time), a booking at a Fleet saved
    address with Fleet's free times, and a switch from home sampling to a doctor (by name) and back all went
    through, in Urdu script, 2.4 to 8 s a turn (one 16.7 s with Fleet's times), no timeout when run one at a time.
    Seen: "cbc" matches three tests (asked which); the model sometimes says "booked" or "saved" before the tool;
    Fleet returned 38 free times including 12:30 AM, 2:00 AM and 4:00 AM (ask the Fleet team); names stay in
    English letters inside the Urdu. Two runs at once timed out on the Space. The user also booked refs 24 and 25
    on the chat screen.
  - Again on 2026-11-23 (caller 03009999999): home (ref 36) and saved (ref 37, Fleet's saved address and its
    first free time, 12:30 AM) went right. Seen: the LLM greeting (tools on, no fixed welcome in forms) once
    pressed six tools before the caller spoke; "blood test" matched two odd tests and, instead of asking, the
    model pressed `start_home_sampling` again with both, so refs 35 and 38 carry "Carbon Monoxide test in
    blood"; `record_patient` pressed six times in one turn (refused as stale) and the reply came empty;
    "Tuesday" mistranslated; replies with `-` lists. The switch run broke when the Space was paused.
- **Designs compared and deleted (2026-11-19 to 2026-11-23):** LiveKit's healthcare example (tasks, nested,
  forms) and restaurant recipe, and CLL's jobs on the restaurant, patient intake and tasks designs, were
  built, run on the Space and deleted on 2026-11-23 at the user's word, without a commit (they are not in
  git). Bookings on the Space with the same data: forms 3 of 3 (20 Nov) and 2 of 2 (23 Nov); restaurant 1 of
  6 and 0 of 4; intake 1 of 4 fully right; tasks 2 of 2 straight calls after fixes, and no switching. Lessons
  for the forms agent: asked a question with its tools on, the 4B model answered it itself (a template name,
  the caller's number unasked, a made-up address); replies with `tool_choice="none"` were often empty,
  `generate_reply(tools=[])` (no tools in the request) was not; a fixed Urdu welcome (`session.say`)
  stopped greetings that pressed tools or came empty; LiveKit's `GetNameTask` split "Ali Raza" into first
  and middle name and refused it, and `GetPhoneNumberTask` refuses numbers starting with 0; with handoffs
  (restaurant) an agent asked for what another agent's tools take and said it was saved, and test names
  went out in Urdu letters; with one agent and every tool (intake) the model took a patient name from
  Fleet's list.
- **Agents' LLM Space (`deploy/hf_vllm`, `your-org/cll-llm-vllm`):** Dockerfile on `vllm/vllm-openai:v0.32.0`
  (`VLLM_VERSION`) and `start.sh`: serves the Space variable `MODEL_ID` with the flags in `VLLM_ARGS` on port
  7860. The agents need `--enable-auto-tool-choice --tool-call-parser qwen3_coder` in `VLLM_ARGS` (README.md
  has the full line). The folder's files are newer than the Space's (comments and a CRLF fix only).
  `scripts/hf_space.py` (status, set, restart, logs, models) reads `HF_LLM_SPACE` and `HF_TOKEN` from `.env`.
  Seen 2026-11-19: `RUNTIME_ERROR`, because the Space was on `t4-small` and a T4 has no bfloat16.
  On 2026-11-23 the user moved it to `t4-small`: it runs with `--dtype float16 --max-num-seqs 16` (the
  default 256 seqs exceed the T4's Mamba cache blocks); start-up about 9 minutes; a `cll_forms` turn took
  a median of about 8 s against about 4 s on the L4 (deploy/hf_vllm/README.md has the line).
- **Chat test screen** (`python -m cll_bot.apps.text_api` -> http://127.0.0.1:8090, `CHAT_UI_HOST`,
  `CHAT_UI_PORT`): transcript (each bot message names the agent or task that spoke) and event stream (caller,
  each tool the LLM called with its arguments and what it returned, handoffs, bot with the state). Local only:
  events hold PII. Text test in the terminal: `scripts/chat.py [--caller 03...]`.
- **Flow pages** (same server, `apps/flows.py`, the user, 2026-12-02; only home sampling): `/flows` draws
  `docs/flows/home_sampling.design.mmd` or `.bot.mmd` with Mermaid 11.17.2 from jsdelivr (2026-12-07; 11.4.1
  ignored the design's `curve: step` and cut labels short; the Mermaid CLI uses 11.17.2 too) (a button
  switches, `#design` / `#bot` in the address, zoom and fit); `/flows/steps` lists the design's steps in
  call order, parsed on every load from the design file (`flows.parse`: the parts between blank lines,
  named by the opening part's arrows; each box's kind from the `class` lines, its bold text, small line,
  `<code>` names and arrows out; the notes). APIs: `/api/flows/{design|bot}`, `/api/steps`. `FLOWS_DIR`
  overrides the folder. For a demo (the user, same day: the bot diagram was too tangled to follow) the
  bot diagram was redrawn on the design's boxes, ids and arrows (65 boxes, as the design's 66), each
  small line saying how the code does it; the old full one (112 boxes, every code branch) is
  `home_sampling.bot.detailed.mmd`. Then (still too many lines across, the user) both were laid out in
  numbered columns, one subgraph per request: 1 New booking, 2 Update, 3 Cancel, 4 Read-back, payment
  and saving; a jump to another column is a circle `(("→ 2"))` (class `jump`), the end of a column a
  circle End, so no line crosses a column. Mermaid places the first-written subgraph on the right, so
  the file holds Cancel, Update, Book (`flows.parse` lists numbered parts by number). A few design boxes
  were folded for it (the update's test lookup into "looked up and checked as in 1", the time check
  into the time box). The bot diagram is the design's file with the bot's small lines (32 boxes).
  Pictures can be checked locally with `mmdc` (Mermaid CLI, local Chrome), never through an online
  renderer.
  For a demo (2026-12-07, the user) both diagrams got a "Focus points" box (the flow in 12 points) beside
  Start, placed with an invisible link `points ~~~ greet` (`check_diagram.py` takes it as a side note;
  no blank line around it, or `/flows/steps` makes a part of it); `/flows/steps` shows it first
  (`summary`), not as a step. "(optional)" names the landmark, card and remark boxes. `curve: step` in
  the front matter (`stepAfter` left arrows at the boxes' corners; the ELK layout scrambled column 1).
  The lines from the `→ 4` circles of columns 2 and 3 to the read-back were dropped: they pulled those
  columns half way down; `/flows/steps` links a circle `→ N` with no arrow out to part N.
- **Live call screen** (same server, `/live`, `apps/live_calls.py`): port `CallFeed`, adapter `postgres`
  (default): each event is `pg_notify`d on `CALL_FEED_CHANNEL` (one sender task per feed keeps the order; payloads
  over ~7.9 KB leave out their largest details, named in `left_out`). The server LISTENs, keeps the last
  `LIVE_KEEP_CALLS` calls in memory and streams them by SSE (`/api/live`). Unmasked, nothing stored. Both pages
  share `chat_ui/common.css` and `common.js`.
- **Call log (E13, port `CallLog`):** `adapters/jsonl/call_log.py` writes `CALL_LOG_DIR/<start time>_<call_id>.jsonl`
  (default `logs/calls`, gitignored), one line per conversation event. A turn is held until its `bot` event, then
  the values named under `private` and digit runs of `CALL_LOG_MIN_DIGITS` are masked (`core/redact.py`) unless
  `CALL_LOG_REDACT=false`.
- **Knowledge (E7, port `KnowledgeBase`, plan 7.5):** `adapters/postgres/knowledge.py` + `core/resolve.py`. Built for
  the old engine; the forms agent uses it (`cll/services/`). `resolve(entity, text)` uses pg_trgm
  `word_similarity`; `facts(entity, id, fields)`; `find(entity, where)` (`{}` lists every item). Ids: test
  `["<id>"]`, doctor `["<area>", "<doctor_name>"]`, `specialty` `["<department>"]`, `doctor_branch` `["<area>"]`.
- **RequestStore** (Postgres `workflow_requests`, migration `0007`): the forms agent keeps its bookings here (the
  reference is the row id). Test runs on 2026-11-20 left rows 20 to 29 (test bookings: 22, 27, 28 and 29 use the
  test number 03009999999, 24 and 25 are the user's own chat-screen tests, the others have made-up names and
  03000000000). Runs on 2026-11-23 left 31 to 38 (tasks: 31 to 34; forms: 35 to 38; 35 and 38 carry a wrong
  extra test; 31, 33, 35 and 37 use 03009999999); the short-reply runs left 43 to 45 (44 and 45 use
  03009999999).
- **Fleet (ports `PatientLookup`, `HomeSampling`):** patient search by phone, saved addresses by phone, home-sampling
  time slots at an address's latitude and longitude. Check with `scripts/find_patient.py <phone> [--date]`.
  Since 2026-11-27 only the time slots are called by default; patients and addresses come from Postgres.

## Pending / open
- **2026-12-01 implementation:** migration `0013` is applied (the integration test `test_postgres_migrate`
  migrates the real database). The user to decide removing a changed booking's last test (now refused);
  CLL's discount card list.
- **Space runs of the new design (2026-12-01, caller 03009999999, `scripts/chat.py`, one at a time; T4,
  6 to 15 s a turn):** the tools that now take `caller_said` (`confirm_booking`, `confirm_doctor`,
  `confirm_cancel`) answered in about 7 s, no hang. Booking with the test said at once: every step's tool
  right (ref 103), but "subah 10 baje" went as `choose_time('7:00 AM')`. Update (CBC added to 103, fee,
  card and payment again) and cancel (103 cancelled) went right, but both start tools were given
  `reference='1042'` (the example in their description) though the caller said none; the update then
  told the caller "103 is not on this number". The ambiguous CBC came as a `-` list. Switching to a doctor
  mid-booking: the number and patient were offered again, ref 104 (doctor, Haris); back in the home
  sampling, the model pressed no tool, asked name, number and address itself, said "پتہ محفوظ کر لیا
  گیا ہے" and pressed `stop_request` at the goodbye. "ghar pe test karwana hai" with no test pressed no
  start tool (2 of 2; it asked the test itself): maybe since `tests` became required. Fleet time slots
  answered 525 once (the re-check before saving; the booking was kept). Not changed yet: the user to say.
- **Space runs after the design fixes (2026-12-01, same setup):** "ghar pe test karwana hai" now pressed
  `start_home_sampling([])` and the design's order held (number, patient, address, tests, card, day).
  Tests named at once were looked up at the tests step. Booking ref 106 (Haris, Lipid 7:00 AM), then
  CBC added (fee, card, read-back, payment again) and cancelled. Still seen: "subah 10 baje" as 7:00 AM;
  `reference='1042'` made up for update and cancel (the update then told "106 is not on this number");
  in a switch to a doctor the carried number and patient were not asked about (keep or change), ref 107
  saved at the go-ahead; back in the home sampling no tool for "A Mall wale pate par", then
  `record_new_address` with A Mall on "kal" (a second A Mall row added on 03009999999, added_by_bot) and
  "تمام تفصیلات محفوظ ہو گئی ہیں" without a tool; a second `start_home_sampling(tests)` listed the test twice.
  After Fleet's 525 (team fixes the time), the scripted "subah 10 baje" pressed change_detail(time),
  then "haan sab theek hai" pressed `choose_time('12:30 AM')` and later `confirm_booking` with old words.
  Fixed then (tests only, not yet run on the Space): the update and cancel start tools' `reference` has no
  example number ("only if the caller said one; never make one up"); the keep-or-change question comes
  first with an Urdu example (`prompts/shared.keep_or_change`); a test named again is listed once and
  told "already in the booking". Open: the resume after a switch; "subah 10 baje" as 7:00 AM.
  On the Space after these fixes (Fleet time slots answered 525 most of the run, so the team fixes the
  time): booking ref 108; the update start tool got `reference=''` and found 108 itself, but the CBC
  options came as a numbered list with names in Urdu letters, "Blood CE complete wala" was sent as
  `add_tests(['CBC'])` again and the model said "added" without it; nothing changed. Cancel of 108 went
  right, though the model put "please provide the booking reference number" in `reference`. The switch
  call went through end to end for the first time: the keep-or-change question came first (in the same
  reply as the go-ahead), doctor ref 109, back in the home sampling every tool right, ref 110 (Haris,
  team time), the test listed once. The duplicate A Mall row (`patient_addresses` id 4, added_by_bot) was
  deleted at the user's word the same day; id 1 is the only address on 03009999999 again.
- **The user's chat, 2026-12-01 (Total RBC):** `test_info` answered from the test list, but asked again the
  model repeated its answer without the tool, then pressed no tool for three turns: "nh mere pass koi nh
  h" got no `apply_discount` (the card stays unanswered) and the model asked "آپ کب آنا چاہتے ہیں؟"
  itself. Fixed through the prompt (tests only, not yet on the Space): `apply_discount` "in any words or
  spelling" (the user: a general rule, no list of phrases); home sampling's SERVICE "never comes
  anywhere; never ask when the caller will come" (the Urdu phrase not quoted, so it is not copied);
  `test_info` "every time, also for a test already explained" in its description, `info.ASKED` and the
  instructions. On the Space the same day: both questions about Total RBC (also the repeated one) went
  to `test_info`, but right after them "nh mere pass koi nh h" again pressed no `apply_discount` and the
  model again asked "آپ کب آنا چاہتے ہیں؟" itself; then tools went astray (start_home_sampling on
  "subah 10 baje", apply_discount on "haan sab theek hai"); nothing saved. Seen twice, so a pattern:
  after a test question mid-step, test_info's result says only "go on with the booking where it was",
  and the model has lost the step's question (asked two turns before). Fixed in general (the user:
  "general wala", tests only, not yet on the Space): `FormAgent` keeps the current step's text
  (`offer(tools, say)`, `current`, `again()`), and every result that does not move the form on repeats it
  instead of "follow the last instructions": test_info mid-booking, a step tool pressed again (`stale`),
  a start tool pressed again. Any step of any form gets it. Not covered: a turn with no tool at all.
  On the Space: after both test questions the bot asked the card question again by itself (the fix
  works), yet "nh mere pass koi nh h" right after it still pressed no `apply_discount` (3 of 3 runs) and
  the model again asked "آپ کب آنا چاہتے ہیں؟"; nothing saved, `stop_request` at the goodbye. So the cause
  is not (only) a lost step. Guess: the name `apply_discount` reads as "apply a discount", so with no card
  the model presses nothing (runs that said "nahi koi card nahi hai" did press it). Proposed: the card
  step's own text says to call it with "none" too; renaming the tool is the user's design call.
  Done (the card step says "Whatever they answer, call apply_discount: ... 'none' when they have no
  card"): with the two test questions before it, still no tool (4 of 4). Without them, the same "nh mere
  pass koi nh h" right after the card question pressed `apply_discount('none')` at once. So neither the
  spelling nor the tool's name is the cause: after `test_info` mid-step, the next answer to the step gets
  no tool, though the step's tool is offered and its question was asked again. Open (the user to choose).
- **The user's chat, 2026-12-02 (sugar test):** "g isi pate pr ay" at the saved-address step pressed no
  `choose_saved_address`, yet the model said "پتہ محفوظ کر لیا گیا ہے"; then "sugar ka test krwana h"
  pressed `test_info` (add_tests is not offered before the address), and test_info's result (`again()`)
  asked the address again, rightly, as it was never saved. Root cause, as above: the 4B model skips the
  step's tool and claims it was done. Options told to the user (nothing chosen yet): (1) thinking on or a
  bigger model on the Space (no code change; slower; the suggested first try, re-running the Total RBC,
  switch and sugar calls); (2) when a step is open and no tool was pressed, a second LLM request asking
  whether the caller answered the step and to call its tool; (3) send a shorter chat (instructions, last
  turns, current step); (4) code matches easy answers ("isi pate") itself (against the user's "fix the LLM
  through the LLM").
- **Open bookings before a new one (2026-12-02, the user; tests only, not yet on the Space):** in a new
  home sampling, after a registered patient, that patient's open bookings on the booking's number (not
  cancelled, visit 2 h or more away; `existing.on_number`) are all read out, and `choose_booking`
  (a reference or `'new'`, `existing.choose_tool(new=True)`) decides: `'new'` goes on to the address
  (`OPEN_ASKED`, cleared by a new number or patient); a reference drops the new booking and opens
  `update_booking` on it (number kept, `asked_reference`), and tests named so far go into it
  (`tests_said`, `changed`), otherwise "what to change". With tests named, the question is "add them to
  one, or a new booking for them" (`bookings.open_bookings`). A new patient or one not asked is not checked.
  A listed booking (here, update, cancel) whose time the team is to fix names no time (the user,
  2026-12-04: "وقت ہماری ٹیم طے کرے گی" in the list confused); the read-back still says it
  (`booking_line(tell_team=)`, `existing.details`).
  Design and bot diagrams updated; a change half done earlier in the call gives way to this one.
- **Goodbye with no step open (2026-12-02):** after booking ref 145, "nh shukriya" and "ok Allah hafiz"
  got no `end_call` (the model said goodbye itself): with no step open, no result named it. Now
  `form_agent.DONE` ("need nothing more in any words ... call end_call at once") ends `ANYTHING_ELSE` and
  `NO_STEP`, and the end_call description says "in any words or spelling, also short Roman Urdu". On the
  Space (after `stop_request`, 2 of 2): "nh shukriya" pressed `end_call` at once. Not re-run after a saved
  booking (same text).
- **Tool calls were dropped from the chat (found 2026-12-02):** LiveKit's `update_tools` takes out of
  the agent's chat every call and result of a tool no longer offered (`agent_activity.py` 801,
  `chat_ctx.copy(tools=)`). The forms agent offers only the step's tools, so past steps' calls vanished:
  in a scripted booking the last request kept 4 of 11 calls, and the LLM saw itself asking every
  question with no tool. Likely the root cause of "no tool, claims it is saved" (sugar, Total RBC, the
  user's chat that day: 6 turns with no tool). Now `FormAgent.offer` keeps the chat whole
  (`update_chat_ctx(..., exclude_invalid_function_calls=False)`); a test checks all 11 calls stay. On
  the Space with the user's chat lines (2 runs): every turn pressed the right tool (12 of 12 each),
  "isi address" pressed `choose_saved_address`, "friday" went to 4 Dec. The scripted "nahi rehne dein"
  at the remark question was kept as the remark and saved refs 147 and 148 (Usama Kareem, Lipid, 4 Dec).
- **Instructions a, b, c (2026-12-02, the user):** `common.TOOL_FIRST` ("Most important: ... even very
  short ('g', 'nh', 'isi wala'), call that question's tool first") stands alone after the identity and
  again at the end (with SHORT); MANNER lost its tool clause; the Tools part says a request goes step by
  step and "never reply to their answer without its tool", test_info in one sentence; GUARDRAILS: "fill a
  tool only with what the caller said in this call, never a guess" (start tools take what was said
  before the steps) and "ask again only when the words answer nothing at all"; `record_phone` no longer
  says "if unclear, do not call" and points to the last tool's result, not the instructions. On the
  Space (with the chat kept whole): the user's chat 2 of 2 and a call of short answers ("g", "nayi",
  "isi wala", "nh", "kal", "g") right at every turn. But "hmm" to the number question pressed
  `record_phone` with the caller's own number (1 of 1; the 2026-11-24 gibberish case is back), and the
  next "g yhi number likh do" pressed `change_detail(phone)`. Open: the user to choose a fix.
- **choose_time hours (2026-12-02):** in the user's chat "subha 10 bjy" went as `choose_time('8:00 AM')`
  (before: 7:00 AM three times). A general rule went into its description (the user's choice over
  `hour + part_of_day` arguments): "Keep the hour the caller said exactly as it is ...; only add AM or
  PM from the part of the day", and the argument's text "with the hour they said unchanged, e.g. 'subah
  10 baje' is 10:00 AM". On the Space, 6 of 6 right: subha 10 (the user's line), subah 9, shaam 5,
  dopahar 2, subah saarhe 10 (10:30 AM), raat 8. If it slips again: `hour + part_of_day`, turned into
  the clock in code. Fleet's time slots answered 525 once that afternoon (team fixes the time); called
  directly right after, 6 of 6 answered in about 1 s.
- **Phone question of a change or cancel (2026-12-02, the user):** a cancel was asked the new booking's
  "اس بکنگ کے لیے کیا آپ کا یہی نمبر ... لکھ دوں؟" (one shared phone step). Now `Job.finds_booking`
  (True for `UpdateBooking`, `CancelBooking`) makes `shared.phone_step` ask "Ask on which mobile number
  the booking was made" with `prompts/shared.ask_booked_phone` ("یہ بکنگ کس موبائل نمبر پر کروائی تھی؟
  کیا اسی نمبر ... پر؟"); `record_phone` says "the booking's mobile number". On the Space: cancel 2 of 2
  and change 1 of 1 asked it so and found ref 150. Still odd: the Urdu after `stop_request` ("معذرت،
  ذرا۔", "جی، بس یہ رہا") — its result has no Urdu example.
- **Adding a test mid-booking (2026-12-02, the user's chat):** "mny ismy 1 or test add krwana h" (no test
  named) pressed `add_tests(['lipid profile'])`, the booking's own test; the result ("already in the
  booking", then the payment question) skipped the wish; asked with no example the model said "میں
  وہاں شامل کر دوں گا" (a man's form). Fixed: `ADD_TESTS` description ("only test names the caller said
  ...; if they name none, do not call it: ask which test, e.g. ASK_OTHER_TEST"); `_take_tests` asks
  "which other test" (`home_sampling.ASK_OTHER_TEST`) when nothing was added and the booking has tests,
  keeping the step's tools. On the Space (2 runs of the user's lines): the "which other test" question
  and its Urdu came right, but the description did not hold: with no test named the model sent
  `add_tests(['Total RBC'])`, a test read out earlier in the call (open booking ref 150), 2 of 2, and
  added it. Turns were slow (10 to 31 s late in the call; one run hit the 280 s limit), maybe the longer
  chat now that tool calls stay; once the reply after `stop_request` was the fixed WELCOME.
- **Uncommitted (2026-12-02):** all the work since 4a18e4f (the design's implementation, migration 0013,
  docs/flows/, the fixes above) is in the working tree, not committed; `docs/flows/` is untracked.
- **Design changes of 2026-12-03, implemented (the user, step by step on the design, then code):**
  the visit day has no limit (`choose_day` takes any date from today on; the next 7 days are listed
  for the tool, `LISTED_DAYS`); no "another day?" (no free time left that day, or taken meanwhile with
  none left: the team fixes the time); the read-back names the patient (`read_back(patient, ...)`,
  cancel too); a new address is followed by `record_landmark` (the address is saved on the number
  only then, with the landmark: migration `0014`, `PatientAddress.landmark`, port `add_address(phone,
  address, landmark)`; a saved address takes its landmark along); the remark is an open question
  (`ASK_REMARK`); an update and a cancel ask the patient's name after the number (`patient_step` in
  finding mode: `ASK_BOOKED_PATIENT`, no new patient, `NAME_NOT_FOUND`) and see only that patient's
  bookings (`existing.on_number` filters by name, `same_patient`); a change that found no booking
  with tests to add starts the new booking with the number and patient kept, not asked
  (`CllFormsState.from_change`, was `patient_not_asked`/`NOT_ASKED`). Design and bot diagrams match box
  by box (80 boxes). On the Space (caller 03009999999), 3 of 3 calls right at every tool: booking 153
  (new address + landmark, "agle mahine 10 tareekh" as 10 Jan, remark), its day changed ("Osama
  Kareem" asked about, "parson"), and cancelled ("Bilal" asked again). The test address it added (id 2)
  was deleted at the user's word the same day; id 1 is the only address on 03009999999 again. Turns
  took 11 to 22 s.
- **Matching the patient's name, final rule (2026-12-03, the user, later the same day; design first):**
  `match_name` gives every registered name whose words take in each word said (the same, closeness >=
  `NAME_MATCH` 0.75, or one letter apart at one length: "aly"/"ali"; was 0.65, which matched
  "raza"/"hamza"), closest first, the full name first on a tie. The full name with no other name
  matching (`is_full_name`) is taken unasked ("Usama Kareem" even with "Usama" on the number); one name
  matching otherwise asks "آپ کے نمبر پر ... رجسٹرڈ ہیں۔ کیا یہ ٹیسٹ انہی کے لیے ہے؟" (`is_it_for`,
  `confirm_patient`); several are read out, only those (`which_of`, `choose_patient(name)` with 'none');
  none or a no: a new patient or the name again (in a change or a cancel: the name again). Form key
  `patient_guess` holds the list; `ASK_FULL_NAME`/`patient_full_name` are gone. Design boxes made
  general (`bask`, `basked`; doctor `pask`, `pasked`). On the Space (03009999999, only "Usama Kareem"
  on it): full name taken, "usama" asked and yes, "usama" + no to a new patient, a cancel's "usama"
  asked: 4 of 4 right. Several matching names, with a test patient "Usama" added for it (id 2, deleted
  right after at the user's word): "usama" read out both and `choose_patient` took the one said,
  "koi nahi" gave 'none' (new patient or the name again), "Usama Kareem" was taken unasked, and a
  cancel's "usama" read out both and took "Usama": 4 of 4 right.
- **A change told back first (2026-12-03, the user: bot wording only, no design change):**
  `CllFormsAgent` notes the answer `change_detail` cleared (`_changing`); when `remember` gets it again
  (the patient: at `patient_details`), the next result starts "First tell the caller the change: ...
  e.g. '...' Then: <step>" (`next_step`, `tell_change`; Urdu `shared.changed(noun, value)`,
  `shared.new_address`, `CHANGED_NOUNS`). Tests added to or taken off a booking that had tests are told
  the same way (`home_sampling.tests_changed`). A first answer is never told back. A reference said at
  a start tool that is none of the patient's bookings is left out unsaid (`existing.pick`): told "20
  tareekh ki booking", the model sent '20' as reference, also after the tool's text said never a date
  (2 of 2). On the Space (booking 155 left unchanged, each call dropped at the read-back): "CBC" added
  and taken off, the address and the day changed, each told first, right. Seen: the CBC options as a
  numbered list again, and after `stop_request` the model's own "کر سکتا ہوں" (a man's form; that
  result has no Urdu example).
- **Speech timings on the live call screen (2026-12-04, the user, for softphone tests with STT and TTS
  on):** `PortSTT(port, on_heard=)` times each `transcribe` (and the utterance's length) and
  `PortTTS(port, on_spoken=)` the time to the first audio chunk and to the last; `worker.handle_call`
  tells the conversation's listeners (live screen, call log) as `stt` {text, ms, audio_ms} and `tts`
  {text, first_audio_ms, ms} events. `/live` shows them in the event stream and under each message
  (caller: STT; bot: LLM = the conversation's `turn_ms`, then TTS first audio); the bot chip "turn" is
  now "LLM". The VAD too (the user, same day): `prewarm` loads Silero with `VAD_MIN_SILENCE_S` (default
  0.55 s, Silero's own; in `.env.example`), a `vad` event {silence_ms} when the caller stops
  (`user_state_changed` speaking -> listening), and a `wait` event {ms} from the caller's last word (that
  stop less the silence) to the bot's voice (`agent_state_changed` -> speaking; `CallerWait`). The
  end-of-turn `min_delay` (0.5 s) runs during STT, so it is not timed apart. Tests:
  `test_livekit_speech_timing.py`. Not yet tried on a call.
- **Replies off the happy path (2026-12-10, the user; design not updated, at the user's word):**
  - Tool `off_script(kind, caller_said)` (`cll/off_script.py`, wording `prompts/off_script.py`), one of
    the agent's own (offered at every step, named in every step's hint and in GUARDRAILS); notes
    nothing. `kind='unclear'` (noise the STT made words of: "hmm", cut off): counted in a row
    (`CallState.turns`, `CllFormsState.unclear`; twice in a turn counts once): 1st sorry + the current
    question (`again()`), 2nd also a quieter place, 3rd the call ends (`ask_once` hangup, `ENDING`:
    "please call again later"; nothing tells the team to call back). `kind='refuses'` (a detail not
    given): 1st says it is needed and asks whether to go on (`NEEDED`), a 2nd in the same request drops
    it (`CllFormsAgent.drop`, shared with `stop_request`; `CllFormsState.refused`, cleared by `finish`).
    It was `not_understood` (one kind) first: the 4B model then took refusals for noise.
  - `common.NEGATIVE` in the Tools part (nahi/nh/na/mat turn the words around); the start tools, the
    yes-tools and `record_patient` say so too; `stop_request` takes "in any words, also in reply to a
    step's question". Replies lose markdown in code (`core.text.spoken`, in `AgentConversation._turn`).
    The worker skips a transcript with no letter or digit.
  - Measured with `scripts/eval_bot.py scripts/eval/off_script.yaml` (the user's lines, each run 3
    times; `--base-url`/`--model` try another LLM; `reply_never` checks the reply; results in
    `logs/eval/`): office 4B 30/48 before, 46/48 after.
  - The user's chat the same evening (a long call off the path) added: `off_script` kind `'confused'`
    (the caller did not understand: the current question again, more simply); tool `request_so_far`
    (what the request holds so far, then the current question again; it had pressed
    `change_detail('tests')` on "ab mere kitny test add h"); `add_tests([])` when no test is named asks
    which; `common.ASIDE` (a side question: answer, then the current question again; never "booked"
    unless a tool says so); `common.DROPPED` said on stop_request (it had said "cancelled" of a booking
    never made); the half-done request's question ends with `DONE`; saved addresses named when several;
    an ambiguous test or doctor asked with an Urdu example; test names in English letters (URDU rule;
    "ڈینگjú"); the day step lists the past 7 days ("guzra hwa saturday" became the coming one); the card
    step names add_tests and request_so_far; `core.text.spoken` also turns "دوں گا/گی" into "دوں".
    24 cases: 63/72 on office 4B. Unstable run to run (each change moved others): at the patient step
    "acha ismy 1 or test add kro" (start_home_sampling with a made-up test, 0-3 of 3), at the card step
    "ismy 1 or test add kro" (apply_discount('none'), 0 of 3 every run), at the day step "g btay ab agy
    kya krna h" (off_script unclear or change_detail, 0-2 of 3). Not measured: the read-back's "nh ye
    sub thk nh h" (asks what to change, in confirm_booking's description).
  - The user's next chat (2026-12-10, a full booking) and their choices:
    - **A booking said yes to is kept when the call ends** (the user: "hifazat bhi lagao"): told "nh
      shukriya" at the remark question, the model pressed end_call and nothing was saved. `Job.keep_confirmed`
      (home sampling and update: payment and remark left empty, a time taken meanwhile left to the
      team), run by `CllFormsAgent.keep_confirmed` from end_call (`end_call_tool(before=)`), the third
      noise in a row, and when the caller hangs up (`AgentConversation._ending`, under the turn lock;
      event `kept_at_end`). The remark step and record_remark say "nh shukriya" is 'none'.
    - **What the bot has no data for, it says so** (the user: "seedha inkar"): `common.NOT_KNOWN`
      ("معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔") opens GUARDRAILS; the card step says which cards
      are known (`DISCOUNT_CARDS`, empty: not known); choose_payment takes a question as no answer.
    - Tests named together that each match several are kept (`TESTS_OPEN`, `_open_test`) and asked one
      after another; add_tests([]) then leaves the rest out.
    - `adapters/memory/requests.py` `MemoryRequestStore` (`ADAPTER_REQUESTS=memory`; the tests'
      `FakeRequests` is it): eval_bot runs each case on a fresh conversation with it. Before that, a
      run kept **booking ref 163** in Postgres (Usama Kareem, Lipid Profile, Ichra, 12 Dec, payment
      empty; a test booking, still open: the user to say whether to cancel it).
    - 28 cases on office 4B: 74/84. The 4 fixes: remark 3/3, cards 3/3, card-discount question 3/3,
      the second test still asked 2/5 (the model picks "Total RBC" itself: a made-up choice, like the
      made-up tests; a `caller_said` check in code is the open option). Still 0/3: "ismy 1 or test add
      kro" at the card step, "g btay ab agy kya krna h" at the day step (change_detail('card')).
- **The caller's own words decide (2026-12-11; the user: "whatever the solution, implement it and test
  it yourself on 4B and 9B; these mistakes must not come again"; design diagrams not updated):** the
  user's chats that day (4B at 12:22; 9B at 14:48 to 16:01) showed a complaint registering a patient as
  0 years, male (patient id 4 "Huzaifa" on 03009999999, still in Postgres), tools not pressed ("note kar
  liya" with none), "dsri booking me kro" choosing open booking 163, "new booking" pressing the start
  tool again, the phone asked again, a test already in the open booking offered to be added to it.
  - **A reply with no tool is asked once more** (`FormAgent.llm_node`): the first answer to the caller's
    words is held back (a turn is spoken only when it ends); with no tool call, the LLM is asked again with
    `_tool_nudge` (`common.no_tool_at_step`: the step's tools and the request's other tools;
    `no_tool_at_start`: the start tools) and the second answer is used if it calls one. Event
    `asked_again` (tool_called) on the screens. Ollama ignores `tool_choice`, so "required" was no option.
  - **The open request's own start tool is not offered** (`FormAgent.offer`; `Job.restarts` keeps it for
    the doctor, whose start tool takes another doctor); `add_tests` is offered at every home sampling step,
    a test named before the tests step kept in `tests_said` (only if named in the caller's words).
  - **`cll/heard.py`: a tool's value must be in the caller's words** (`CallState.heard`, the lines since the
    step was asked, `FormAgent.heard_since_asked`), else the tool keeps nothing and says what to do
    (`CllFormsAgent.answer_now`: the question's own tool now if the words answer it, else the question
    again with its Urdu example): `record_new_patient` age (digits must match) and gender; `record_phone`
    the caller's own number only with a yes or a number said; `record_patient` no-name words or digits
    (`shared.no_name_words`, when no name on the number matches); `choose_booking` a reference when the
    caller asked for a new/other booking (then the new booking goes on at once); `choose_saved_address` only
    the one the words pick (`heard.chose`, `option_scores`); `record_new_address` not a question and only
    words said; an option of a test still to be chosen (`_unchosen`), and the test asked about sent again
    takes the option the words pick (`heard.picked`); `apply_discount('none')` needs a "no";
    `choose_payment` the method said, no discount question; `choose_day`/`choose_time` a day or time word
    or a number; the confirm tools (`confirm_booking`, `confirm_cancel`, `confirm_doctor`) a clear yes in
    this turn's words (`heard.agrees`: no "no", change or question); `change_detail` a detail named
    (`heard.DETAIL_WORDS` or its value's words); `transfer_to_human` a person asked for or agreed to when
    offered (`tools.transfer_tool(check)`); `start_cancel_booking` cancel words; a step's tool after
    `off_script` in the same turn, or on sounds alone ("hmm"), keeps nothing. `test_info` with no question
    words books the test instead (`info.wanted_done`; an answer to its own "which one?" stays info).
  - **Open bookings:** the question says when the tests are already in the open booking
    (`bookings.already_booked`); a booking chosen keeps the new one aside (`FROM_NEW`), put back
    (`put_back_new`) when the caller goes back (start_home_sampling) or drops the change
    (`Job.dropped`, called by `CllFormsAgent.drop`), its open bookings not asked again.
  - `off_script` kind `'question'` (asked something no tool answers: what earlier results told, else not
    known); a 'question' with a "no" and no question word is a refusal. `spoken()` turns the bot's first
    person present (سکتا ہوں, رہی ہوں) into the lab's ہم. Test info answers say "not known" for what the
    list does not tell (the report's time was made up).
  - **Eval (`scripts/eval_bot.py`):** patients, saved addresses and free times in memory from
    `scripts/eval/seed.yaml` (`ADAPTER_PATIENTS=memory`, `ADAPTER_HOME_SAMPLING=memory`, `MEMORY_SEED`;
    open bookings by case, `MEMORY_BOOKINGS`), so test calls write nothing; whole calls (`turns`), outcome
    checks (`expect: [any]`, `form_has`, `form_lacks`, `events_never`, `after: saved / patients_added`),
    `--reasoning-effort`, `--jobs`. `scripts/eval/chats.yaml` (the user's chats of that day, 12 cases) and
    `variants.yaml` (83 lines meaning the same, written by agents and kept only when others read the same
    meaning). Run 4B and 9B in parallel (separate models on the server).
  - **Measured on the office server:** before, `off_script.yaml` 4B 76/84, 9B (thinking) 73/80; the user's
    chat lines failed as in their chats. The run before the server's Ollama stopped answering (see the
    local LLM note): 4B 102/108 (4 of the 6 were the eval's own over-strict checks, since fixed), 9B 29/30
    on the chats. **9B with thinking off calls almost no tools (0 of 3 even asked again, even with a short
    prompt): use 9B with `LLM_REASONING_EFFORT=medium`**; 4B with `none`.
  - Open: patient id 4 "Huzaifa" (0 years) and the 14:52 chat's new patient (23, male) on 03009999999 are
    bot-made test data in Postgres (delete at the user's word); test booking 163 stays open until its day.
- **Call-center test cases (2026-12-11, the user's `Call_Center_Bot_Test_Cases.md` in their Downloads:
  run every case, change no code, report in `test_report.md`):** paused at the user's word ("abhi sub stop
  krdo", to go on the next day). Ready in `scripts/eval/call_center/`: `fixtures.py` (the fixture's tests
  and doctors in a separate database `cll_testcases`, never `cll`), `seed.yaml` (patients, addresses,
  HS-1001..1005, free times, in memory), `cases.yaml` (276 entries: the 267 cases, some split a/b/c),
  `run_cases.py` (real LLM from `.env`; `--only`, `--sections`; records in `logs/eval/call_center/`),
  `run_scripted.py` (section Q and N07 on the scripted LLM), `check.py` (verdicts; `--show`, `--report`;
  readings to go in a `verdicts.yaml`), `report_head.md`. Done: Q and N07, 11 PASS, Q09 FAIL (the 2-hour
  rule is not checked again when a change is saved). BLOCKED: G02, J18, M07 (discount cards are code),
  H12 (no Fleet-slow mock). **Run 2026-12-14 on the office qwen3.5:4b, thinking off (the user: 4B
  only)**, `--live` (live screen of a chat server on 8091 with `CALL_FEED_CHANNEL=call_events_testcases`):
  `test_report.md` at the root, **267 cases: PASS 193, FAIL 70, BLOCKED 4**. The 127 REVIEW or auto-FAIL
  cases were judged from their transcripts (`verdicts.yaml`; a reading replaces the automatic reasons).
  Main failures: "kal wali" picked the 16 Dec booking, not the 15 Dec one (J01, A14, S10, S12); the own
  number taken with no yes (B06, B07) and spoken digits refused by the code (B03); "Aisha" not matched to
  Ayesha (C05, C06, R24); guesses instead of asking (E07, E08, F07, D10); weak yes taken (I08b, O08b);
  easypaisa as card (I04); a change's new value not taken (M02, M08, J06, R31 to R34); "pehle X wala
  khatam karo" drops a request instead of pausing it (L01, S07, S08, S27); doctor by plain words
  ("skin wala", "bachon ka", "Dr Ahmed": R03, R06, R11); a new address leaves the time to the team (P02).
  4 calls got the English apology (an LLM request failed). An earlier, unfinished Space run: 9 records in
  `logs/eval/call_center_space/`.
- **Fixes for those failures (2026-12-14, the user: "dynamic, not hardcoded"; design diagrams NOT updated;
  unit tests 348 pass, section Q 12/12; not yet re-run on the 4B, the office Ollama was down):**
  - `cll/when.py`: the day ("kal", "parson", "2 din pehle", weekdays, "N tareekh", "15 january 2099", the
    last said unless a "no" follows) and the time ("gyarah bje", "saarhe 10 subah", with or without the
    part of the day) read from the caller's words; `choose_day`/`choose_time` take them over the model's.
  - `existing.said_booking`: a booking picked by reference, day ("kal wali"), place ("dusri wali";
    past the list is asked again: `heard.BEYOND`) or tests, over the model's. `heard.chose`: with several
    options a yes or "wohi" picks none; the city ("Lahore", `PLACE_WORDS`) picks no address.
  - Phone: `heard.digits_said` (digits spoken one by one too) is the number; "0300123" is refused; a
    "no" is no yes to the own number; digits name `change_detail('phone')`.
  - Names: `caller.sounds_like` (same consonants: "Aisha"/"Ayesha"); `heard.as_said` keeps the caller's
    spelling ("ali rza" is asked about, not taken as "Ali Raza"). Age: `heard.age_said` ("6 mahine" = 0;
    "1 saal se kam" left to the range check), `record_new_patient(age: float)`.
  - `heard.agrees` refuses hedges (shayad, lekin, "..."); easypaisa etc. are no card
    (`pays_other_way`, `ONLY_CASH_OR_CARD`); an unknown card is told first (`card_unknown`); a change
    may change the payment (`UpdateBooking.answers`); add_tests needs the test named (`names_test`,
    "khoon ka test" asks which); "CBC hata do" is a change, not a cancel (`REMOVE`,
    `removes_from_booking`); the 2-hour rule is checked again when a change or cancel is saved
    (`existing.too_late_now`).
  - `form_agent.llm_node`: a failed LLM request is asked once more (`FAILED`); a reply in English
    letters (60+, more than Urdu) is asked again (`_reply_nudge`, `common.mostly_latin`). Refusals got
    Urdu examples (`NOT_MOBILE`, `NO_AGE`, `NO_GENDER`, doctor `on_leave`).
  - Words that may answer more (`FormAgent.may_answer`): the request's opening line (6+ words) and this
    turn's words after a start or a `change_detail` go with each step (`common.said_already`), and the
    checks read them (`heard_since_asked` falls back to them).
  - Requests: each job has `named_by` words and `named_rank`; `heard.requests_named` splits a line on
    aur/and/","; `stop_request` with another request named switches to it ("pehle" keeps this one) or
    drops this one for it; two asked at once: the other is offered when the first ends
    (`FormAgent.also_asked`); a request offered back has an Urdu example (`shared.go_on_with`); with no
    tool and no request open, the nudge names the request the words ask for (`no_tool_named`).
  - Carried answers (also into a resumed request) are a step of their own (`_keep_step`,
    `keep_details`), before the request's questions. A change pressed at the open-bookings question goes
    to `choose_booking` (`FormAgent.press`). `request_so_far` tells kept requests too. `off_script`
    kind `upset` (calm, offer a person). The transfer event carries the unfinished requests
    (`transfer_tool(handover=)`).
  - Doctor: every specialty is offered (one with all doctors on leave is told none free); a doctor or
    kind said in plain words that matches no name lets the LLM pick the specialty (`_not_matched`); "Dr
    Ahmed" with several asks which; the go-ahead says the team fixes the time (`TIME_BY_TEAM`).
  - Open (the user to decide): P02, a new address has no map position so the team fixes the time (the
    case wants 11:30 booked); S25 ("HS wala cancel kar do" means drop the half-done one).
- **Local LLM (2026-12-10):** `LLM_REASONING_EFFORT` (sent as `reasoning_effort` when set; `none` for
  Ollama, which ignores `chat_template_kwargs`; empty for vLLM). Ollama on the user's laptop
  (`qwen3.5:4b`, `qwen3.5:4b-bf16`, models on `D:\ollama\models`) and on an office server
  (`http://192.168.1.20:11434/v1`, `qwen3.5:4b` and `qwen3.5:9b` Q4_K_M, both on its GPU at once; port
  8001 there is the Qwen3-ASR STT server).
- **Waiting for the user (2026-12-03):**
  - "mny test krwana h" (no "ghar"): the bot should first ask "is it a home visit?". If the caller will
    come to a branch: (a) tell them any branch, (b) name the nearest branch (needs branch data), or
    (c) `transfer_to_human`. Once chosen: the design box first (`home_sampling.design.mmd`, the column
    layout), then the bot diagram, then code, then the Space.
  - `add_tests` filled with a test from earlier in the call though the caller named none: a
    `caller_said` argument checked in code, or more prompt work.
  - "hmm" taken as yes to the number (`record_phone`): a prompt example or a `caller_said` check.
  - Offered, not asked for: an Urdu example after `stop_request`; a retry for Fleet's free times;
    measuring the slow turns (10 to 31 s); cancelling test refs 147 and 148 if they are still open.
- **Address said, no tool (2026-11-27):** told "45 c block sample colony ichra lahore", the model pressed no
  tool, said "پتہ محفوظ کر لیا گیا ہے" and lost the day said next. Fixed through the prompt:
  `record_new_address` says "call it at once, before you say anything" with Roman Urdu address examples,
  the new-address step says so too, GUARDRAILS also forbids "saved" or "noted" without a tool. On the
  Space, 3 of 3 runs then pressed it at once. **Seen in those runs (3 of 3):** at the read-back with the
  team fixing the time, "subha ky wqt" pressed `confirm_booking`: refs 65, 66, 67 (03009999999, Haris,
  Lipid Profile, my test runs). The new-address ask came as "نوٹ کریں، براہِ کرم نیا پتہ ...". In the
  user's own chat at the same time (saved address): "kal ky din" pressed no `choose_day`, and "g han agy
  baijh de" pressed `change_detail(phone)`.
- **Fixed 2026-11-24 (tests only, not yet run on the Space):** a greeting turn on the Space pressed
  `transfer_to_human` and `end_call` in turn six times, said nothing and took 73 s. Now the forms agent says a
  fixed Urdu welcome (`common.WELCOME`, `session.say`, no LLM request), and `tools.py` `_ask_once` lets each
  control event be asked once a call (`CallState.asked`); a second press, or any after the hangup, is refused.
- **Next (the user to say):** the forms agent's other weak points seen on the Space: a start tool pressed again with test
  options the caller never chose (take only tests the caller said, or wait for the answer); the same step
  tool pressed many times in one turn, then an empty reply (send the last step's text again instead of
  STALE); `choose_day` does not check the day is in its list.
- **Fixed 2026-11-26 (tests only, not yet run on the Space):** replies with `-` lists. After LiveKit Academy's
  "Writing instructions" lesson, `common.SPOKEN` (a phone call read out by a voice: no markdown, bullets,
  numbered lists, `-`, `*` or emoji) is in the output rules, and the `audio=` / `text=` variants are gone:
  the instructions are one string, so the chat screen tests what a call gets (the conversation's session is
  text-only on a call too). The instructions (`cll/agent.py` `instructions`) now follow the lesson's order
  under `##` headings: identity (`lab`), Output rules (MANNER, URDU, SHORT, SPOKEN), Tools, Services (each
  job's SERVICE), Guardrails (`common.GUARDRAILS`, was RULES), then SHORT again at the end. Its wording
  was then cut from 565 to 453 words (about 85 of them Urdu; the lesson aims at about 300), keeping every
  rule born of a mistake seen on the Space.
  Run on the Space the same day, side by side with the old prompt (HEAD, same caller lines, one call at a
  time; caller 03009999999): no `-` lists and replies in Urdu script on both; no clear gain or loss from the
  new prompt (the same lines give different replies run to run, temperature 0 or not). Seen on **both**:
  - `confirm_booking` (no arguments) after "haan theek hai" got no answer from the Space for 64 s
    (`APIConnectionError`), 2 of 2 runs: the suspect below (a tool with no arguments) looks right. The
    next line ("nahi bas, Allah hafiz") then pressed `confirm_booking` (refs 61 and 62, both on
    03009999999) and the bot asked "کچھ اور کیوں نہیں چاہیے؟".
  - Going back from home sampling to a half-done doctor booking failed: no `start_doctor_appointment`;
    "number baad mein" taken as yes to the phone, the doctor's name as an answer to the address step
    (new prompt) or as `change_detail` (old).
  - Names in mixed letters (ڈاکٹر عali); the new prompt once wrote branches in Urdu letters
    (جہاڑ ٹاؤن), the old one kept them in English letters.
  - "CBC" once led to `add_tests("Blood C/E")` (ambiguous again) and a "confirmed" said without a tool
    (new prompt; the next run went right).
  Fleet answered `401 Token has expired or been revoked` (and once 500) on 2026-11-26: the saved-address
  path was not tried.
- **Test questions (2026-11-26, the user):** the model had explained RBC and CBC from its own knowledge
  (no tool to ask). Now `cll/info.py` `info_tool` gives `test_info(test)`, one of the agent's own tools
  (offered at every step, so `ALWAYS` in the tests has five). It resolves the test and tells the test
  list's `why`, preparation (`preparation_needed`, "None" told as none), fasting (told both ways) and
  price (`services/lab_tests.py` `TEST_INFO`; `what_tested` and `how_used` are long UK articles, not
  sent), with "answer only what was asked, add nothing" and then go on with the booking or offer to book
  (`prompts/info.py`). An ambiguous name asks which, then `test_info` again with the full listed name
  (`WHICH`). The instructions name it in Tools and GUARDRAILS forbid explaining a test from the model's
  own knowledge; every step's hint ends with `info.ASKED` (mid-booking, the model answered a fasting
  question itself, wrongly, until then). On the Space after the fixes: RBC, CBC (with "which one"),
  lipid and HbA1c fasting, before and in the middle of a booking, all through the tool, and the booking
  went on; replies up to 44 words.
- **Warm, gender-neutral Urdu (2026-11-26, the user):** replies sounded like a form ("آپ کا نام کیا
  ہے؟"). The persona (`common.lab`: the lab's warm, polite and helpful representative, نمائندہ, no
  personal name), MANNER (a kind front-desk person; after the tool, a short acknowledgement جی / جی بہتر
  / شکریہ and a gentle ask بتا دیجیے / فرمائیے / ضرور; "how are you" answered with thanks), SHORT
  (about 25 words, was 20), `example` ("Say it kindly"), END_INSTRUCTIONS (a warm goodbye), and every
  step's Urdu example rewritten warmly (`prompts/shared.py`, `home_sampling.py`, `doctor.py`). The voice
  may be a man's or a woman's, so the bot's Urdu about itself shows no gender (`common.NEUTRAL`: ہم,
  subjunctive کروں / دوں, never کرتا/کرتی, رہا/رہی, گا/گی); `test_cll_prompts.py` checks every Urdu text
  we write against `GENDERED`. On the Space: a home sampling like the user's chat and a doctor
  appointment (ref 64) went through in the warm wording, no gendered forms seen; `confirm_booking`
  again got no answer for 65 s (twice in that call), `confirm_doctor` (also no arguments) answered.
- **Doctor go-ahead (2026-11-26, tests only, not yet run on the Space):** in the user's chat, asked
  "کیا میں ... آپ کی تفصیل آگے بھیج دوں؟" and told "g agy baijhy meri tafseel", the model pressed no tool
  for four turns, asked for name, number and **address** itself (copying the home sampling just before)
  and said "saved". The question is now "... کے ساتھ آپ کی اپوائنٹمنٹ کے لیے آگے بڑھوں؟" and
  `confirm_doctor` is "Call when the caller agrees, in any words, ..." (the user: no list of yes-phrases).
  GUARDRAILS also says "Ask only what the last tool's result asks; never ask for a detail yourself ..."
  (the user's choice of a general fix over a line per job). On the Space the same day: "acha thk h
  confirm krdo" pressed `confirm_doctor`, but "g agy baijhy meri tafseel" still pressed no tool and the
  model asked for a name (and, after a home sampling, number and address), with or without the home
  sampling before it: the caller's own words "send my details" make it collect them. Also seen: "doctor
  ki appointment bhi krwani h" in the middle of a home sampling pressed no start tool, and Fleet's saved
  addresses answered a non-JSON body.
- **Doctor timing with the part of the day (2026-11-26, the user: through the prompt, not code):**
  `common.TIMES` in the output rules (صبح / دوپہر / شام / رات with their hours and two examples) and "Say
  the timing with ..." in the doctor's details step. On the Space, 7 doctors: 10 AM to 12 PM, 8 to 10 PM,
  12 to 2 PM and "Afternoon / Evening" came out right; 4 PM was said دوپہر twice (TIMES says شام), and 6
  PM once. Doctor B (Mon to Fri and Sat apart) came as a `-` list. Seen too: **Monday said
  as منگل** in 3 of 7 (Asma Anwar, Doctor A, Doctor B, whose Saturday became جمعہ), though the
  step gives "Monday (پیر)".
  Then (same day) the doctor's days and the weekdays inside the timing are given in Urdu only
  (`doctor.urdu_weekdays`), and TIMES got a third example ('04:00 PM – 06:00 PM' is شام). On the Space:
  every doctor's days right (7 of 7, Doctor B and Doctor C's weekday and Saturday timings too, without
  a list) and 4 PM said شام; but Sara Nawaz's 8 to 10 PM, رات before, was now شام 3 of 3 runs. The
  first turn for Doctor A got no reply from the Space (agent still busy after 200 s) in 3 of 4
  runs, the tool's result being there.
  Then TIMES gave one example per part (10 AM صبح, 2 PM دوپہر, 5 PM شام, 8 PM رات) instead of ranges.
  On the Space: 10 AM, 12 PM, 2 PM and 5 PM right, Doctor C's Saturday 7 PM رات; **8 PM still شام**
  (Sara Nawaz, 2 of 2, though the example says رات 8 بجے); Doctor D's two spans merged into "2 to
  8"; Doctor B's timing left out; "dr e" pressed no start tool; Doctor A again no reply.
  The prompt alone does not hold the hours steady; `urdu_time` in the step's text would (the user chose
  the prompt).
- **Fleet patient search answered HTTP 500 on 2026-11-23** (`scripts/find_patient.py 03009999999`), not a token
  error; the designs went on without Fleet. It answered again later that day.
- **Space timeouts:** some requests get no answer for 30 s (seen most with the deleted tasks, nested and
  restaurant designs, also in forms); the same request also answered in 2 to 3 s. Suspects: vLLM's
  `qwen3_coder` parser on a tool with no arguments, or the Space holding the stream. Two runs at once time out.
- **Softphone test call** through the full path: not yet reported by the user.
- **Call control:** hangup works on a phone call (2026-12-04, the user: the line stayed open after the
  goodbye): the worker does what LiveKit's `EndCallTool` does (that tool would close the conversation's
  text-only session, not the room's): `hang_up_after` waits for the goodbye's playout (+
  `HANGUP_GRACE_S` 0.5 s), then `session.shutdown()`, `ctx.delete_room()` (drops the SIP caller) and
  `ctx.shutdown()`. Not yet tried on a call. Transfer is still only logged (no target decided); the chat
  screen ends the call on both.
- **Knowledge matching quality (parked by the user 2026-11-04, do not fix unasked):** generic words such as
  "test" drag `resolve` to wrong names ("CBC test"); plain-language names ("sugar test", "skin specialist")
  need aliases in the data.
- **GitHub:** `main` is pushed to `your-org/cll-agentic-bot`. An org push rule blocks `.github/agents`, so that
  folder is gitignored and local only; `.github/skills` stays in git. Never add `.github/agents` to a commit.
- **Set-aside prototype (2026-11-03):** a LiveKit tools/tasks version, a call monitor UI and call log are in
  `git stash list` ("LiveKit agent prototype ..."); reuse parts from there, do not pop it whole. Lesson then: the
  LLM invented answers whenever it could; every answer must be checked by code.
- **Leftovers:** Postgres still has the `call_log` and `call_log_events` tables (prototype test calls, with numbers
  and names), `sessions` (old engine) and `0004_call_log` in `schema_migrations`. `.env` may still have `LLM_*`,
  `ROUTER_*`, `REPHRASE_*`, `SESSION_TTL_S`, `WORKFLOWS_DIR`, `VOICE_AGENT` and `MONITOR_*`, unused by the code.
- **Ask the user / Fleet team:**
  - Use `latitude`/`longitude` or `google_latitude`/`google_longitude` for time slots? They are equal today.
  - Fleet `sex` codes beyond 1 = male and 0 = not specified.
  - The STT Space's accuracy and latency.
- **Plan open decisions** (plan section 16) that are still relevant: transfer target, SMS API, results-inquiry
  verification rule, data approver, call volume.
