"""Test rows for the as-is tables, shared by the Postgres tests."""

from __future__ import annotations

from typing import Any

from cll_bot.adapters.postgres._table import TableWriter


def make_row(writer: type[TableWriter[Any]], *first: Any, **values: str) -> Any:
    """A row with the given leading values and named text values; every other column is ""."""
    rest = dict.fromkeys(writer.columns[len(first) :], "") | values
    return writer.row_type(*first, *rest.values())
