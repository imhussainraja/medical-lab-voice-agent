"""CallLog as one JSON Lines file per call (plan E13): one line per event, with its time.

A turn's events are held until the turn ends (the bot's reply) or the call ends, because the
private values a turn names are only known by then; personal data is then masked
(core/redact.py) unless CALL_LOG_REDACT is off. The "private" list itself is never written.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self

from cll_bot.core.env import env_bool, env_int, env_str
from cll_bot.core.redact import redact

logger = logging.getLogger(__name__)

PRIVATE = "private"  # details key with the values to mask
TURN_ENDS = frozenset({"bot", "end"})  # events that close a turn (or the call)


@dataclass(frozen=True)
class CallLogConfig:
    directory: Path = Path("logs/calls")
    redact: bool = True  # plan 10.7: logs redact personal data by default
    min_digits: int = 7  # digit runs this long are masked (phone numbers, not booking references)

    @classmethod
    def from_env(cls) -> CallLogConfig:
        return cls(
            directory=Path(env_str("CALL_LOG_DIR", str(cls.directory))),
            redact=env_bool("CALL_LOG_REDACT", cls.redact),
            min_digits=env_int("CALL_LOG_MIN_DIGITS", cls.min_digits),
        )


class JsonlCallLog:
    """Implements the CallLog port. A failing write is logged and never stops the call."""

    def __init__(self, config: CallLogConfig) -> None:
        self._config = config
        self._pending: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._private: dict[str, set[str]] = defaultdict(set)
        self._files: dict[str, Path] = {}

    @classmethod
    def from_env(cls) -> Self:
        return cls(CallLogConfig.from_env())

    def record(self, call_id: str, event: str, details: Mapping[str, Any]) -> None:
        line = {"at": datetime.now(UTC).isoformat(), "event": event}
        line |= {key: value for key, value in details.items() if key != PRIVATE}
        self._private[call_id].update(str(value) for value in details.get(PRIVATE, ()))
        self._pending[call_id].append(line)
        if event in TURN_ENDS:
            self._write(call_id)
        if event == "end":
            self._forget(call_id)

    async def close(self) -> None:
        for call_id in list(self._pending):
            self._write(call_id)
            self._forget(call_id)

    def _write(self, call_id: str) -> None:
        lines, self._pending[call_id] = self._pending[call_id], []
        if self._config.redact:
            lines = redact(lines, self._private[call_id], self._config.min_digits)
        try:
            path = self._path(call_id)
            with path.open("a", encoding="utf-8") as file:
                file.writelines(json.dumps(line, ensure_ascii=False, default=str) + "\n" for line in lines)
        except OSError as e:
            logger.warning("call log not written", extra={"call_id": call_id, "reason": type(e).__name__})

    def _path(self, call_id: str) -> Path:
        """<directory>/<start time>_<call id>.jsonl, so files sort by when the call started."""
        if call_id not in self._files:
            self._config.directory.mkdir(parents=True, exist_ok=True)
            started = datetime.now().strftime("%Y%m%d-%H%M%S")
            self._files[call_id] = self._config.directory / f"{started}_{_safe(call_id)}.jsonl"
        return self._files[call_id]

    def _forget(self, call_id: str) -> None:
        for kept in (self._pending, self._private, self._files):
            kept.pop(call_id, None)


def _safe(call_id: str) -> str:
    return "".join(char if char.isalnum() or char in "-_" else "_" for char in call_id)
