"""A table loaded as a whole from one dataclass, for the "store the source as-is" writers."""

from __future__ import annotations

from dataclasses import astuple, fields
from typing import Any, ClassVar, Generic, TypeVar

from cll_bot.adapters.postgres._sql import insert_sql, quote
from cll_bot.adapters.postgres.database import PostgresAdapter

RowT = TypeVar("RowT")


class TableWriter(PostgresAdapter, Generic[RowT]):
    """Replaces every row of `table` with the given rows, atomically.

    Subclasses set `table` and `row_type`; the dataclass fields of `row_type` are the table's
    columns in order, so the migration and the model are the only places that name them. A table
    that also holds rows from elsewhere sets `replaced`, the SQL condition of the loaded rows.
    """

    table: ClassVar[str]
    row_type: ClassVar[type[Any]]
    replaced: ClassVar[str] = "true"
    columns: ClassVar[tuple[str, ...]]
    _insert: ClassVar[str]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.columns = tuple(f.name for f in fields(cls.row_type))
        cls._insert = insert_sql(cls.table, cls.columns)

    async def replace(self, rows: list[RowT]) -> None:
        pool = await self._database.pool()
        async with pool.acquire() as conn, conn.transaction():
            await conn.execute(f"DELETE FROM {quote(self.table)} WHERE {self.replaced}")
            await conn.executemany(self._insert, [astuple(row) for row in rows])
