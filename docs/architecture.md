# Architecture: ports and adapters

Every external module (LiveKit, Postgres, RAG, Jev, STT, TTS, business APIs, SMS) and the conversation itself sit behind a port. Replacing one means writing a new adapter for the same port and changing config. The other modules do not change.

```
             apps/ (entry points)
                  |
             config/container.py  -- picks one adapter per port from env
                  |
             adapters/
   (each implements one port, may use its vendor library)
                  |
             core/ (models + ports, depends on nothing)
```

## Ports
| Port | Purpose | Current adapter |
|------|---------|-----------------|
| `Conversation` | What a voice framework calls: start_call, handle_turn, end_call | `cll_forms` (LiveKit Agents, `adapters/livekit_agents/`); `echo` for voice path checks |
| `SpeechToText` | Utterance audio to Roman Urdu text | `stt_qwen_asr` |
| `TextToSpeech` | Reply text to audio chunks | `tts_zonos` (`tts_omnivoice` before 2026-12-22) |
| `RequestStore` | Requests a conversation submits, until a lab API takes them (table `workflow_requests`) | `postgres` |
| `CallLog` | Every event of a call with timings, personal data masked | `jsonl` (`memory` for tests) |
| `CallFeed` | Every event of a call as it happens, for the live call screen (`/live`); nothing stored | `postgres` (LISTEN / NOTIFY; `memory` for tests) |
| `KnowledgeBase` | resolve and facts over approved tables | `postgres` |
| `Retriever` | RAG over approved documents | `pgvector_rag` |
| `BusinessApi` | Bookings, reschedule, cancel, results | `fleet` |
| `PatientLookup` | Patients and saved addresses by phone number | `fleet` |
| `HomeSampling` | Home-sampling time slots at an address | `fleet` |
| `DoctorWriter` | Store the doctor CSV as-is, one `doctors` table | `postgres` |
| `LabTestWriter` | Store the test list CSV as-is (table `test`) | `postgres` |
| `CallControl` | Transfer, hangup | `livekit` |
| `SmsSender` | SMS | to decide |

`adapters/memory/` holds in-memory and mock versions of ports for tests.

## The conversation (adapters/livekit_agents)
CLL's forms agent runs on LiveKit Agents behind the `Conversation` port: one text-only `AgentSession` per
call, no room or audio. An LLM (`LLM_*`, Qwen3.5-4B on vLLM, `deploy/hf_vllm`) drives the call through
the agent's tools; code works out each step of a job's form. Tools ask for a transfer or a hang-up as control events; the voice worker or
the chat screen carries them out. The container gives the conversation the call log and the live call
feed as listeners.

CLL's own jobs (`livekit_agents/cll/`) read the lab's data through ports, never through other adapters:
the conversation class lists the ports it `needs` (knowledge, patients, home_sampling, requests), and
the container builds each from its own `ADAPTER_<PORT>` and passes them to `from_env(**ports)`. Any
adapter can declare `needs` the same way.

## Dependency rules (checked by `lint-imports`, see pyproject.toml)
- `core` imports nothing from the project and no vendor library.
- Adapters import `core` and their own vendor library. They never import each other, `config` or `apps`.
- Only `config/container.py` and `apps/` know concrete adapter classes.

## Replacing a module, example: LiveKit to Pipecat
1. Add `adapters/pipecat/` that calls the `Conversation` port and wraps `SpeechToText` / `TextToSpeech`.
2. Implement `CallControl` there.
3. Add an entry point in `apps/` and register the adapter in `container.py`.
4. Run the contract tests in `tests/contract/` against the new adapter.

Nothing in the other adapters changes.
