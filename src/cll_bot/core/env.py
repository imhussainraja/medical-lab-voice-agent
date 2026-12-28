"""Typed environment variable readers used by every adapter's config.

Pass a default to make a variable optional; without one it is required. An empty value counts as unset.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def _read(name: str, default: T | None, cast: Callable[[str], T]) -> T:
    value = os.getenv(name)
    if value:
        return cast(value)
    if default is None:
        raise RuntimeError(f"Environment variable {name} is required")
    return default


def env_str(name: str, default: str | None = None) -> str:
    return _read(name, default, str)


def env_int(name: str, default: int | None = None) -> int:
    return _read(name, default, int)


def env_float(name: str, default: float | None = None) -> float:
    return _read(name, default, float)


def env_bool(name: str, default: bool | None = None) -> bool:
    """true/yes/on/1 or false/no/off/0, in any case."""
    return _read(name, default, _bool)


def _bool(value: str) -> bool:
    word = value.strip().casefold()
    if word in {"true", "yes", "on", "1"}:
        return True
    if word in {"false", "no", "off", "0"}:
        return False
    raise RuntimeError(f"not a yes/no value: {value!r}")
