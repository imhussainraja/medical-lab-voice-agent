"""Shared asyncpg connection pool for every Postgres-backed adapter.

Connection settings come from the standard libpq variables (PGHOST, PGPORT, PGUSER, PGPASSWORD,
PGDATABASE), which asyncpg reads itself and docker compose uses for the container.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from types import TracebackType
from typing import Self

import asyncpg

from cll_bot.core.env import env_int
from cll_bot.core.errors import EndpointError

# What asyncpg raises when Postgres is down, refuses a query or the connection breaks.
DB_ERRORS = (OSError, asyncpg.PostgresError, asyncpg.InterfaceError)


@dataclass(frozen=True)
class DatabaseConfig:
    pool_min_size: int = 0
    pool_max_size: int = 5
    server_settings: dict[str, str] = field(default_factory=dict)  # e.g. {"search_path": "..."}

    @classmethod
    def from_env(cls) -> DatabaseConfig:
        return cls(
            pool_min_size=env_int("PG_POOL_MIN_SIZE", cls.pool_min_size),
            pool_max_size=env_int("PG_POOL_MAX_SIZE", cls.pool_max_size),
        )


class Database:
    """Creates the pool on first use, so adapters can be built synchronously."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        self._pool: asyncpg.Pool | None = None
        self._lock = asyncio.Lock()

    async def pool(self) -> asyncpg.Pool:
        async with self._lock:
            if self._pool is None:
                self._pool = await self._connect()
            return self._pool

    async def _connect(self) -> asyncpg.Pool:
        """Create the pool and prove it works, so bad settings fail here and not on a later query."""
        pool: asyncpg.Pool | None = None
        try:
            pool = await asyncpg.create_pool(
                min_size=self._config.pool_min_size,
                max_size=self._config.pool_max_size,
                server_settings=self._config.server_settings,
            )
            await pool.execute("SELECT 1")
            return pool
        except DB_ERRORS as e:
            if pool is not None:
                await pool.close()
            raise EndpointError(f"Postgres: {type(e).__name__}: {e}") from e

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def __aenter__(self) -> Database:
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.close()


class PostgresAdapter:
    """Base of every Postgres-backed adapter: holds the Database, builds it from env and closes it."""

    def __init__(self, database: Database) -> None:
        self._database = database

    @classmethod
    def from_env(cls) -> Self:
        return cls(Database(DatabaseConfig.from_env()))

    async def close(self) -> None:
        await self._database.close()
