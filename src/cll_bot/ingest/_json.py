"""JSON reading shared by the parsers of saved API answers. Values are kept exactly as delivered."""

from __future__ import annotations

import json
from collections.abc import Collection
from pathlib import Path
from typing import Any, TypeVar

from pydantic import TypeAdapter, ValidationError

T = TypeVar("T")


class JsonFormatError(ValueError):
    """The file does not have the expected form; nothing is guessed. Messages never hold values (PII)."""


def read_json(path: Path, encoding: str | None = None) -> Any:
    with path.open(encoding=encoding or "utf-8-sig") as f:
        return json.load(f)


def objects(data: Any, what: str) -> list[dict[str, Any]]:
    """The items of a JSON list of objects."""
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise JsonFormatError(f"expected a JSON list of {what} objects")
    return data


def check_keys(item: dict[str, Any], known: Collection[str], where: str) -> None:
    """Refuse keys that have no field, so nothing is dropped unseen."""
    unknown = sorted(set(item) - set(known))
    if unknown:
        raise JsonFormatError(f"{where}: unknown keys {unknown!r}")


def validate(adapter: TypeAdapter[T], data: Any) -> T:
    """Build the models; a failure names only where and what kind, not the values."""
    try:
        return adapter.validate_python(data)
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['type']}" for e in error.errors())
        raise JsonFormatError(problems) from None
