"""KnowledgeBase over the loaded tables, with pg_trgm fuzzy matching of what the caller said.

Each entity is an EntitySpec over a TableWriter's table: its columns are the facts that can be
asked for, so adding an entity is one spec. An id is the JSON list of the row's key values as
text, so tables keyed by several columns need no id column; an entity keyed by a column that
repeats (a doctor's department) has one item per distinct value. Caller text only ever travels as
a query parameter.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Any, Self

from cll_bot.adapters.postgres._sql import quote
from cll_bot.adapters.postgres._table import TableWriter
from cll_bot.adapters.postgres.database import Database, DatabaseConfig, PostgresAdapter
from cll_bot.adapters.postgres.doctors import PostgresDoctors
from cll_bot.adapters.postgres.lab_tests import PostgresLabTests
from cll_bot.core.models import Candidate, ResolveResult
from cll_bot.core.resolve import ResolveConfig, classify


@dataclass(frozen=True)
class EntitySpec:
    table: type[TableWriter[Any]]  # the table and its columns
    key: tuple[str, ...]  # columns that identify one row
    name: str  # the column spoken back to the caller
    search: tuple[str, ...]  # columns matched against what the caller said

    def __post_init__(self) -> None:
        unknown = {*self.key, self.name, *self.search} - set(self.table.columns)
        if unknown:
            raise ValueError(f"{self.table.table}: no columns {sorted(unknown)}")

    @cached_property
    def resolve_sql(self) -> str:
        """$1 caller text, $2 minimum score, $3 row limit."""
        keys = ", ".join(f"{quote(k)}::text AS {quote(f'key_{i}')}" for i, k in enumerate(self.key))
        score = f"greatest({', '.join(f'word_similarity($1, {quote(c)})' for c in self.search)})"
        name = quote(self.name)
        return (
            f"SELECT * FROM (SELECT DISTINCT {keys}, {name} AS name, {score} AS score,"
            f" similarity($1, {name}) AS name_score FROM {quote(self.table.table)}) AS matches"
            " WHERE score >= $2 ORDER BY score DESC, name_score DESC, length(name) LIMIT $3"
        )

    def find_sql(self, fields: list[str], unless: list[str] | None = None) -> str:
        """$1.. the values of `fields`, in order, then a lower-case text array per `unless` field. No
        fields and no `unless`: every item."""
        unless = unless or []
        if fields or unless:
            self._known([*fields, *unless])
        keys = ", ".join(f"{quote(k)}::text AS {quote(f'key_{i}')}" for i, k in enumerate(self.key))
        equal = [f"{quote(f)}::text = ${i}" for i, f in enumerate(fields, start=1)]
        excluded = [
            f"NOT lower(btrim({quote(f)}::text)) = ANY(${i}::text[])"
            for i, f in enumerate(unless, start=len(fields) + 1)
        ]
        where = " AND ".join(equal + excluded)
        return (
            f"SELECT DISTINCT {keys}, {quote(self.name)} AS name, 1.0 AS score"
            f" FROM {quote(self.table.table)}{f' WHERE {where}' if where else ''} ORDER BY name"
        )

    def facts_sql(self, fields: list[str]) -> str:
        self._known(fields)
        where = " AND ".join(f"{quote(k)}::text = ${i}" for i, k in enumerate(self.key, start=1))
        return f"SELECT {', '.join(quote(f) for f in fields)} FROM {quote(self.table.table)} WHERE {where}"

    def _known(self, fields: list[str]) -> None:
        unknown = [f for f in fields if f not in self.table.columns]
        if unknown or not fields:
            raise ValueError(f"unknown or no fields {unknown or fields!r}; known: {list(self.table.columns)}")

    def candidate(self, row: Mapping[str, Any]) -> Candidate:
        key = [row[f"key_{i}"] for i in range(len(self.key))]
        return Candidate(json.dumps(key, ensure_ascii=False), row["name"], float(row["score"]))

    def key_values(self, id: str) -> list[str] | None:
        """The key values inside an id, or None when it is not an id of this entity."""
        try:
            values = json.loads(id)
        except ValueError:
            return None
        valid = isinstance(values, list) and len(values) == len(self.key)
        return values if valid and all(isinstance(v, str) for v in values) else None


ENTITIES: dict[str, EntitySpec] = {
    "test": EntitySpec(PostgresLabTests, key=("id",), name="name", search=("name", "synonyms")),
    "doctor": EntitySpec(
        PostgresDoctors, key=("area", "doctor_name"), name="doctor_name", search=("doctor_name", "department")
    ),
    # A doctor's department ("Gynaecologist") and the branches doctors sit at ("Johar Town, Lahore").
    "specialty": EntitySpec(PostgresDoctors, key=("department",), name="department", search=("department",)),
    "doctor_branch": EntitySpec(PostgresDoctors, key=("area",), name="area", search=("area",)),
}


class PostgresKnowledgeBase(PostgresAdapter):
    """Implements the KnowledgeBase port."""

    def __init__(
        self,
        database: Database,
        config: ResolveConfig | None = None,
        entities: Mapping[str, EntitySpec] = ENTITIES,
    ) -> None:
        super().__init__(database)
        self._config = config or ResolveConfig()
        self._entities = entities

    @classmethod
    def from_env(cls) -> Self:
        return cls(Database(DatabaseConfig.from_env()), ResolveConfig.from_env())

    async def resolve(self, entity: str, text: str) -> ResolveResult:
        spec = self._spec(entity)
        pool = await self._database.pool()
        rows = await pool.fetch(spec.resolve_sql, text, self._config.min_score, self._config.candidate_limit)
        return classify(text, [spec.candidate(row) for row in rows], self._config)

    async def facts(self, entity: str, id: str, fields: list[str]) -> dict[str, Any]:
        spec = self._spec(entity)
        sql = spec.facts_sql(fields)
        key = spec.key_values(id)
        if key is None:
            return {}
        pool = await self._database.pool()
        row = await pool.fetchrow(sql, *key)
        return dict(row) if row else {}

    async def find(
        self, entity: str, where: Mapping[str, str], unless: Mapping[str, Collection[str]] | None = None
    ) -> list[Candidate]:
        spec = self._spec(entity)
        unless = unless or {}
        sql = spec.find_sql(list(where), list(unless))
        excluded = [[value.strip().lower() for value in values] for values in unless.values()]
        pool = await self._database.pool()
        return [spec.candidate(row) for row in await pool.fetch(sql, *where.values(), *excluded)]

    def _spec(self, entity: str) -> EntitySpec:
        try:
            return self._entities[entity]
        except KeyError:
            raise ValueError(f"unknown entity {entity!r}; known: {sorted(self._entities)}") from None
