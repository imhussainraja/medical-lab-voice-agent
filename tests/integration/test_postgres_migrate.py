from __future__ import annotations

from cll_bot.adapters.postgres.database import Database
from cll_bot.adapters.postgres.migrate import MIGRATIONS_DIR, load_migrations, migrate


async def test_migrate_is_idempotent_and_records_every_file(database: Database):
    await migrate(database)

    assert await migrate(database) == []
    pool = await database.pool()
    recorded = {row["version"] for row in await pool.fetch("SELECT version FROM schema_migrations")}
    assert {version for version, _ in load_migrations(MIGRATIONS_DIR)} <= recorded


async def test_required_extensions_are_installed(database: Database):
    await migrate(database)

    pool = await database.pool()
    names = {row["extname"] for row in await pool.fetch("SELECT extname FROM pg_extension")}
    assert {"pg_trgm", "vector"} <= names
