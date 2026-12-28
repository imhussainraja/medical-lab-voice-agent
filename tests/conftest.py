from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable

import pytest
from dotenv import load_dotenv
from websockets.asyncio.server import Server, ServerConnection, serve

from cll_bot.adapters.postgres.database import Database, DatabaseConfig
from cll_bot.core.errors import EndpointError

Handler = Callable[[ServerConnection], Awaitable[None]]
StartServer = Callable[[Handler], Awaitable[str]]


@pytest.fixture
async def ws_server() -> AsyncIterator[StartServer]:
    """Start a local WebSocket server with the given handler and return its URL."""
    servers: list[Server] = []

    async def start(handler: Handler) -> str:
        server = await serve(handler, "127.0.0.1", 0)
        servers.append(server)
        host, port = server.sockets[0].getsockname()[:2]
        return f"ws://{host}:{port}"

    yield start
    for server in servers:
        server.close()
        await server.wait_closed()


@pytest.fixture
async def database() -> AsyncIterator[Database]:
    """A Database on the Postgres from .env; the test is skipped when it is not reachable."""
    load_dotenv()
    db = Database(DatabaseConfig(pool_max_size=2))
    try:
        await db.pool()
    except EndpointError as e:
        pytest.skip(f"Postgres not reachable: {e}")
    yield db
    await db.close()


@pytest.fixture
async def isolated_database(database: Database) -> AsyncIterator[Database]:
    """A Database whose tables live in a throwaway schema, for tests that wipe whole tables."""
    schema = f"pytest_{uuid.uuid4().hex[:12]}"
    pool = await database.pool()
    await pool.execute(f"CREATE SCHEMA {schema}")
    db = Database(DatabaseConfig(pool_max_size=2, server_settings={"search_path": f"{schema}, public"}))
    yield db
    await db.close()
    await pool.execute(f"DROP SCHEMA {schema} CASCADE")
