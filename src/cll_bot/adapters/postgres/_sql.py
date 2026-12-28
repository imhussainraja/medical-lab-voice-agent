"""SQL text built from column lists, so tables and dataclasses stay the single source of names."""

from __future__ import annotations

from collections.abc import Sequence


def quote(identifier: str) -> str:
    """Quote a column or table name so reserved words ("when") are safe."""
    return '"' + identifier.replace('"', '""') + '"'


def insert_sql(table: str, columns: Sequence[str]) -> str:
    names = ", ".join(quote(c) for c in columns)
    params = ", ".join(f"${i}" for i in range(1, len(columns) + 1))
    return f"INSERT INTO {quote(table)} ({names}) VALUES ({params})"


def select_sql(table: str, columns: Sequence[str], where: str, order_by: str) -> str:
    """Select the columns of the rows whose `where` column equals $1."""
    names = ", ".join(quote(c) for c in columns)
    return f"SELECT {names} FROM {quote(table)} WHERE {quote(where)} = $1 ORDER BY {quote(order_by)}"
