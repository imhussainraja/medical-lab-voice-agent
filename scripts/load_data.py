"""Load a source file into storage exactly as it is. Re-running replaces the previous load.

Usage: python scripts/load_data.py <dataset> <path> [--encoding cp1252]
  python scripts/load_data.py doctors data/raw/doctors.csv
  python scripts/load_data.py lab_tests data/raw/lab_tests.csv
  python scripts/load_data.py patients data/raw/patients.json   (Fleet's patient search JSON)
  python scripts/load_data.py patient_addresses data/raw/patient_addresses.json   (number -> addresses)
Without --encoding, a CSV starting with a UTF-8 BOM is read as UTF-8, any other as cp1252; JSON is UTF-8.
"""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from cll_bot.config.container import Container
from cll_bot.ingest import doctors, lab_tests, patient_addresses, patients


@dataclass(frozen=True)
class Dataset:
    """How to parse one kind of source file; its writer port (default: the key) has replace(rows)."""

    parse_file: Callable[[Path, str | None], list[Any]]
    unit: str
    port: str | None = None


DATASETS: dict[str, Dataset] = {
    "doctors": Dataset(doctors.parse_file, unit="doctors"),
    "lab_tests": Dataset(lab_tests.parse_file, unit="tests"),
    "patients": Dataset(patients.parse_file, unit="patients", port="patient_records"),
    "patient_addresses": Dataset(patient_addresses.parse_file, unit="addresses"),
}


async def main(name: str, path: Path, encoding: str | None) -> None:
    load_dotenv()
    dataset = DATASETS[name]
    parsed = dataset.parse_file(path, encoding)
    writer = Container.from_env().build(dataset.port or name)
    try:
        await writer.replace(parsed)
    finally:
        await writer.close()
    print(f"{len(parsed)} {dataset.unit} loaded from {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dataset", choices=DATASETS)
    parser.add_argument("path", type=Path)
    parser.add_argument("--encoding")
    args = parser.parse_args()
    asyncio.run(main(args.dataset, args.path, args.encoding))
