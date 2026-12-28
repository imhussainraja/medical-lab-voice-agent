from __future__ import annotations

import json

import pytest

from cll_bot.adapters.postgres.database import Database
from cll_bot.adapters.postgres.migrate import migrate
from cll_bot.adapters.postgres.requests import PostgresRequestStore
from cll_bot.core.errors import EndpointError
from cll_bot.core.models import RequestStatus, StoredRequest


async def test_requests_are_kept_with_a_reference(isolated_database: Database):
    await migrate(isolated_database)
    store = PostgresRequestStore(isolated_database)
    data = {"tests": [{"id": '["16"]', "name": "CBC"}], "patient_name": {"id": None, "name": "Test Caller"}}

    first = await store.save("home_sampling", "call-1", data)
    second = await store.save("home_sampling", "call-2", {})

    pool = await isolated_database.pool()
    row = await pool.fetchrow(
        "SELECT workflow, call_id, data::text FROM workflow_requests WHERE id = $1", int(first)
    )
    assert int(second) > int(first)
    assert (row["workflow"], row["call_id"]) == ("home_sampling", "call-1")
    assert json.loads(row["data"]) == data


async def test_open_requests_are_found_by_number_changed_and_cancelled(isolated_database: Database):
    await migrate(isolated_database)
    store = PostgresRequestStore(isolated_database)
    first = await store.save("home_sampling", "c1", {"phone": "03001234567", "day": "2026-12-02"})
    await store.save("home_sampling", "c2", {"phone": "03111111111"})
    await store.save("doctor_appointment", "c3", {"phone": "03001234567"})
    second = await store.save("home_sampling", "c4", {"phone": "03001234567"})

    found = await store.find_open("home_sampling", "03001234567")
    await store.update(first, {"phone": "03001234567", "day": "2026-12-03"})
    await store.cancel(second)

    assert [request.reference for request in found] == [first, second]
    assert found[0] == StoredRequest(first, {"phone": "03001234567", "day": "2026-12-02"})
    after = await store.find_open("home_sampling", "03001234567")
    assert [(r.reference, r.data["day"]) for r in after] == [(first, "2026-12-03")]  # the cancelled one goes
    pool = await isolated_database.pool()
    row = await pool.fetchrow("SELECT status, updated_at FROM workflow_requests WHERE id = $1", int(second))
    assert row["status"] == RequestStatus.CANCELLED and row["updated_at"] is not None
    with pytest.raises(EndpointError, match="no open request"):  # a cancelled booking cannot change
        await store.cancel(second)
    with pytest.raises(EndpointError, match="not a reference"):
        await store.update("abc", {})
