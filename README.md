# CLL AgenticBot

Urdu / Roman Urdu voice bot for Anonymous Lab's call center.

```
Softphones -> LiveKit SIP (:5080) -> LiveKit Server (:7880) -- Redis
           -> one room per caller -> one agent per room
              agent: Silero VAD -> STT (Qwen3-ASR) -> Conversation port -> TTS (Hosted Urdu TTS)
```

## Layout
```
src/cll_bot/
  core/        models, ports (contracts), errors, env helpers; depends on nothing
  adapters/    one folder per replaceable module (livekit, livekit_agents, stt_qwen_asr, tts_zonos, ...)
               livekit_agents/: the Conversation port run by LiveKit Agents (CLL's forms agent)
  config/      settings and the container that picks adapters
  apps/        entry points (voice_worker, text_api)
deploy/        docker-compose.yml (LiveKit server, SIP, Redis, Postgres + pgvector)
               hf_vllm/: the agents' LLM (Qwen3.5-4B on vLLM) as a Hugging Face Space
scripts/       migrate.py, load_data.py, find_patient.py, setup_sip.py, ping_endpoints.py
tests/         unit (fake WebSocket servers) and integration (real Postgres, skipped when it is down)
docs/          architecture.md
```
See [docs/architecture.md](docs/architecture.md) for the module rules.

## Setup
```
uv venv --python 3.13 .venv
uv pip install --python .venv -e ".[voice,api,postgres,fleet,dev]"
cp .env.example .env          # set HOST_IP to this machine's LAN IP and a long LIVEKIT_API_SECRET
```

## Run
```
docker compose --env-file .env -f deploy/docker-compose.yml up -d    # LiveKit server, SIP, Redis, Postgres
.venv/Scripts/python scripts/migrate.py                              # Postgres schema (safe to re-run)
.venv/Scripts/python scripts/load_data.py doctors data/raw/doctors.csv                     # data as-is
.venv/Scripts/python scripts/load_data.py lab_tests data/raw/lab_tests.csv                 # -> table test
.venv/Scripts/python scripts/load_data.py patients data/raw/patients.json                  # Fleet's patient search JSON
.venv/Scripts/python scripts/load_data.py patient_addresses data/raw/patient_addresses.json  # number -> Fleet's addresses
.venv/Scripts/python scripts/setup_sip.py                            # inbound trunk + room-per-caller rule
.venv/Scripts/python scripts/ping_endpoints.py                       # real TTS, then TTS audio -> STT
.venv/Scripts/python scripts/find_patient.py 03009999999             # Fleet: patients, addresses, slots
.venv/Scripts/python -m cll_bot.apps.voice_worker dev                # the agent worker
.venv/Scripts/python -m cll_bot.apps.text_api                       # chat test screen: http://127.0.0.1:8090
                                                                     # live calls (phone and text): /live
.venv/Scripts/python scripts/chat.py                                 # the same in the terminal
```
Call from a softphone in direct-IP mode (no registration), G.711 PCMU/PCMA, UDP:
`sip:1000@<HOST_IP>:5080`. The conversation is CLL's home sampling and doctor appointment on the forms
design (`ADAPTER_CONVERSATION=cll_forms`), on the real data (Postgres doctors and tests, Fleet patients,
addresses and free times; bookings go to the request store): the caller speaks Roman Urdu, the bot answers
in Urdu script, and the chat screen's caller number is searched in Fleet. It needs the LLM Space (`LLM_*`,
see deploy/hf_vllm and `scripts/hf_space.py`).

## Checks
```
.venv/Scripts/pytest                 # unit tests
.venv/Scripts/lint-imports           # module independence contracts
.venv/Scripts/ruff check src scripts tests
.venv/Scripts/ruff format --check src scripts tests
```
