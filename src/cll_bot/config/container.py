"""Wiring: the only place that knows which concrete adapter implements each port.

To replace a module: add an adapter under cll_bot/adapters/ with a `from_env()` classmethod,
register its class path below, and set ADAPTER_<PORT> in the environment. Nothing else changes.
An adapter that uses other ports lists them in a `needs` class attribute; the container builds them
(from their own ADAPTER_<PORT>) and passes them to its `from_env(**ports)`.
"""

from __future__ import annotations

import importlib
from typing import Any

from cll_bot.config.settings import Settings

# port -> adapter name -> "module:Class"
ADAPTERS: dict[str, dict[str, str]] = {
    "conversation": {
        "echo": "cll_bot.adapters.memory.conversation:EchoConversation",
        "cll_forms": "cll_bot.adapters.livekit_agents.cll.conversation:CllFormsConversation",
    },
    "stt": {"qwen_asr": "cll_bot.adapters.stt_qwen_asr.client:QwenAsrSTT"},
    "tts": {
        "zonos": "cll_bot.adapters.tts_zonos.client:ZonosTTS",
        "omnivoice": "cll_bot.adapters.tts_omnivoice.client:OmniVoiceTTS",
    },
    "doctors": {"postgres": "cll_bot.adapters.postgres.doctors:PostgresDoctors"},
    "lab_tests": {"postgres": "cll_bot.adapters.postgres.lab_tests:PostgresLabTests"},
    "knowledge": {"postgres": "cll_bot.adapters.postgres.knowledge:PostgresKnowledgeBase"},
    "requests": {
        "postgres": "cll_bot.adapters.postgres.requests:PostgresRequestStore",
        "memory": "cll_bot.adapters.memory.requests:MemoryRequestStore",
    },
    "patient_records": {"postgres": "cll_bot.adapters.postgres.patients:PostgresPatients"},
    "patient_addresses": {"postgres": "cll_bot.adapters.postgres.patients:PostgresPatientAddresses"},
    "patients": {
        "postgres": "cll_bot.adapters.postgres.patients:PostgresPatientLookup",
        "fleet": "cll_bot.adapters.fleet.patients:FleetPatientLookup",
        "memory": "cll_bot.adapters.memory.patients:MemoryPatientLookup",
    },
    "home_sampling": {
        "fleet": "cll_bot.adapters.fleet.home_sampling:FleetHomeSampling",
        "memory": "cll_bot.adapters.memory.patients:MemoryHomeSampling",
    },
    "call_log": {
        "jsonl": "cll_bot.adapters.jsonl.call_log:JsonlCallLog",
        "memory": "cll_bot.adapters.memory.call_log:MemoryCallLog",
    },
    "call_feed": {
        "postgres": "cll_bot.adapters.postgres.call_feed:PostgresCallFeed",
        "memory": "cll_bot.adapters.memory.call_feed:MemoryCallFeed",
    },
}


class Container:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @classmethod
    def from_env(cls) -> Container:
        return cls(Settings.from_env())

    def conversation(self) -> Any:
        """The Conversation port. One that takes listeners is told every call event by the call log and
        the live call feed, and closes them with itself."""
        conversation = self.build("conversation")
        if hasattr(conversation, "listeners"):
            for port in ("call_log", "call_feed"):
                sink = self.build(port)
                conversation.listeners.append(sink.record)
                conversation.owned.append(sink)
        return conversation

    def load(self, port: str) -> Any:
        """The class of the port's adapter, imported with those of the ports it needs, without building
        them. The voice worker loads its ports at start-up: LiveKit plugins (the agents' LLM) refuse to
        register outside the main thread, where a call's job runs."""
        name = self._settings.adapters.get(port)
        path = ADAPTERS.get(port, {}).get(name or "")
        if path is None:
            raise ValueError(f"No adapter {name!r} registered for port {port!r}")
        module, cls = path.split(":")
        adapter = getattr(importlib.import_module(module), cls)
        for need in getattr(adapter, "needs", ()):
            self.load(need)
        return adapter

    def build(self, port: str) -> Any:
        adapter = self.load(port)
        needs = {need: self.build(need) for need in getattr(adapter, "needs", ())}
        return adapter.from_env(**needs)
