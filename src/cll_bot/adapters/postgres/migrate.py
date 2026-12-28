"""Apply the SQL files in migrations/ in name order, each once, each in its own transaction."""

from __future__ import annotations

import asyncio
from pathlib import Path

from cll_bot.adapters.postgres.database import Database

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
ADVISORY_LOCK_ID = 7_242_001  # serializes concurrent migrate runs

CREATE_LEDGER = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""


def load_migrations(migrations_dir: Path) -> list[tuple[str, str]]:
    """Return (version, sql) pairs in apply order; the version is the file name without .sql."""
    return [(path.stem, path.read_text(encoding="utf-8")) for path in sorted(migrations_dir.glob("*.sql"))]


async def migrate(database: Database, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    """Return the versions applied by this run (empty when the schema is up to date)."""
    migrations = await asyncio.to_thread(load_migrations, migrations_dir)
    pool = await database.pool()
    async with pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock($1)", ADVISORY_LOCK_ID)
        try:
            await conn.execute(CREATE_LEDGER)
            applied = {row["version"] for row in await conn.fetch("SELECT version FROM schema_migrations")}
            new = [(version, sql) for version, sql in migrations if version not in applied]
            for version, sql in new:
                async with conn.transaction():
                    await conn.execute(sql)
                    await conn.execute("INSERT INTO schema_migrations (version) VALUES ($1)", version)
            return [version for version, _ in new]
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", ADVISORY_LOCK_ID)
