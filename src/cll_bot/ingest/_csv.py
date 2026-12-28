"""CSV reading shared by every parser. Cells come back exactly as written; nothing is stripped."""

from __future__ import annotations

import codecs
import csv
from pathlib import Path

DEFAULT_ENCODING = "cp1252"  # most source files are Excel exports, not UTF-8


def detect_encoding(path: Path) -> str:
    """UTF-8 when the file starts with a UTF-8 byte order mark ("CSV UTF-8" export), else DEFAULT_ENCODING."""
    with path.open("rb") as f:
        return "utf-8-sig" if f.read(len(codecs.BOM_UTF8)) == codecs.BOM_UTF8 else DEFAULT_ENCODING


def read_rows(path: Path, encoding: str | None = None) -> list[list[str]]:
    csv.field_size_limit(1 << 30)  # some exports pad rows wider than the default limit allows
    with path.open(newline="", encoding=encoding or detect_encoding(path)) as f:
        return list(csv.reader(f))
