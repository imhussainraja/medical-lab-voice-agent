"""Which adapter implements each port. Chosen by ADAPTER_<PORT> env variables, not code."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_ADAPTERS: dict[str, str] = {
    "conversation": "cll_forms",  # CLL's jobs on the forms design; echo: greet and repeat (voice path checks)
    "stt": "qwen_asr",
    "tts": "zonos",  # Hosted Urdu TTS, since 2026-12-22 (the user); omnivoice: the earlier one
    "doctors": "postgres",
    "lab_tests": "postgres",
    "knowledge": "postgres",
    "requests": "postgres",  # Fleet when its booking API is available
    "patient_records": "postgres",  # Fleet's patient search data, loaded by scripts/load_data.py
    "patient_addresses": "postgres",  # Fleet's saved address data, loaded by scripts/load_data.py
    "patients": "postgres",  # patients and saved addresses from our copy of Fleet's data; fleet: live
    "home_sampling": "fleet",
    "call_log": "jsonl",  # memory: no files
    "call_feed": "postgres",  # the live call screen; memory: only within one process
}


@dataclass(frozen=True)
class Settings:
    adapters: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_ADAPTERS))

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            adapters={
                port: os.getenv(f"ADAPTER_{port.upper()}") or name for port, name in DEFAULT_ADAPTERS.items()
            }
        )
