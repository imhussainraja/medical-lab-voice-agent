"""What a CallFeed publishes for one conversation event, shared by the CallFeed adapters."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

PRIVATE = "private"  # the personal data an event names: for logs to mask, not shown


def feed_event(call_id: str, event: str, details: Mapping[str, Any]) -> dict[str, Any]:
    """{"call_id", "event", "at", **details}, without the private list."""
    line = {"call_id": call_id, "event": event, "at": datetime.now(UTC).isoformat()}
    return line | {key: value for key, value in details.items() if key != PRIVATE}
