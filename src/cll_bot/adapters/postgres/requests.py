from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

import asyncpg

from cll_bot.adapters.postgres.database import DB_ERRORS, PostgresAdapter
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import RequestStatus, StoredRequest

T = TypeVar("T")

INSERT_REQUEST = """
INSERT INTO workflow_requests (workflow, call_id, data) VALUES ($1, $2, $3::jsonb) RETURNING id
"""
FIND_OPEN = """
SELECT id, data::text AS data FROM workflow_requests
WHERE workflow = $1 AND data ->> 'phone' = $2 AND status = 'open' ORDER BY id
"""
UPDATE_REQUEST = """
UPDATE workflow_requests SET data = $2::jsonb, updated_at = now() WHERE id = $1 AND status = 'open'
"""
CANCEL_REQUEST = """
UPDATE workflow_requests SET status = 'cancelled', updated_at = now() WHERE id = $1 AND status = 'open'
"""


class PostgresRequestStore(PostgresAdapter):
    """Implements the RequestStore port. The reference is the row id."""

    async def save(self, workflow: str, call_id: str, data: dict[str, Any]) -> str:
        request_id = await self._run(
            "saving a request", lambda pool: pool.fetchval(INSERT_REQUEST, workflow, call_id, _json(data))
        )
        return str(request_id)

    async def find_open(self, workflow: str, phone: str) -> list[StoredRequest]:
        rows = await self._run("finding requests", lambda pool: pool.fetch(FIND_OPEN, workflow, phone))
        return [StoredRequest(str(row["id"]), json.loads(row["data"]), RequestStatus.OPEN) for row in rows]

    async def update(self, reference: str, data: dict[str, Any]) -> None:
        await self._change(reference, "updating", UPDATE_REQUEST, _json(data))

    async def cancel(self, reference: str) -> None:
        await self._change(reference, "cancelling", CANCEL_REQUEST)

    async def _change(self, reference: str, what: str, sql: str, *values: Any) -> None:
        """Change one open request; an unknown or closed reference is an error."""
        if not reference.isdigit():
            raise EndpointError(f"Postgres {what} request {reference!r}: not a reference")
        done = await self._run(f"{what} a request", lambda pool: pool.execute(sql, int(reference), *values))
        if done != "UPDATE 1":
            raise EndpointError(f"Postgres {what} request {reference}: no open request")

    async def _run(self, what: str, query: Callable[[asyncpg.Pool], Awaitable[T]]) -> T:
        try:
            return await query(await self._database.pool())
        except DB_ERRORS as e:  # the message never holds the request's data
            raise EndpointError(f"Postgres {what}: {type(e).__name__}") from e


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False)
