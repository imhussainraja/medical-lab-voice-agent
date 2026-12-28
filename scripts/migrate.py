"""Bring the Postgres schema up to date. Safe to re-run.

Usage: python scripts/migrate.py
"""

from __future__ import annotations

import asyncio

from dotenv import load_dotenv

from cll_bot.adapters.postgres.database import Database, DatabaseConfig
from cll_bot.adapters.postgres.migrate import migrate


async def main() -> None:
    load_dotenv()
    async with Database(DatabaseConfig.from_env()) as database:
        applied = await migrate(database)
    print(f"applied: {', '.join(applied)}" if applied else "schema is up to date")


if __name__ == "__main__":
    asyncio.run(main())
