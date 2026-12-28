"""Chat test screen: talk to the conversation in text and watch what happens in each turn.
The same server shows live calls (phone and text) at /live (apps/live_calls.py), and the home sampling
diagrams and the design's steps at /flows and /flows/steps (apps/flows.py).

Run: python -m cll_bot.apps.text_api   then open http://127.0.0.1:8090 (chat), /live (calls) or /flows
The event stream shows what callers say (names, numbers), so it binds to this machine only
unless CHAT_UI_HOST says otherwise. Events are kept in memory per call and dropped when it ends.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from cll_bot.apps.flows import router as flows_router
from cll_bot.apps.live_calls import UI, LiveCalls, follow
from cll_bot.apps.live_calls import router as live_router
from cll_bot.config.container import Container
from cll_bot.core.env import env_int, env_str
from cll_bot.core.models import TurnResult


class NewCall(BaseModel):
    caller: str | None = None  # the number the call comes from; Fleet is searched for it


class Turn(BaseModel):
    text: str


class Calls:
    """The open calls and the events each one has not yet handed to the screen."""

    def __init__(self) -> None:
        self.open: set[str] = set()
        self._events: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def listen(self, call_id: str, event: str, details: dict[str, Any]) -> None:
        self._events[call_id].append({"event": event, "at": datetime.now(UTC).isoformat(), **details})

    def answer(self, call_id: str, result: TurnResult) -> dict[str, Any]:
        """The reply, its control events, and every event since the last answer."""
        events, self._events[call_id] = self._events[call_id], []
        return {"call_id": call_id, **asdict(result), "trace": events}

    def forget(self, call_id: str) -> None:
        self.open.discard(call_id)
        self._events.pop(call_id, None)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    load_dotenv()
    calls, container = Calls(), Container.from_env()
    conversation = container.conversation()
    if hasattr(conversation, "listeners"):  # a stand-in conversation (echo) has no events
        conversation.listeners.append(calls.listen)
    feed = container.build("call_feed")  # its own connection, to listen to every process's calls
    app.state.live = LiveCalls(env_int("LIVE_KEEP_CALLS", 10))
    following = asyncio.create_task(follow(feed, app.state.live))
    app.state.calls, app.state.conversation = calls, conversation
    try:
        yield
    finally:
        following.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await following
        for call_id in list(calls.open):
            await conversation.end_call(call_id)
        await conversation.close()
        await feed.close()


app = FastAPI(title="CLL bot chat test", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=UI), name="static")
app.include_router(live_router)
app.include_router(flows_router)


@app.middleware("http")
async def always_fresh_pages(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Pages and their script and style are checked with the server on every load, so a browser never
    runs an old common.js against a new page."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/", include_in_schema=False)
async def page() -> FileResponse:
    return FileResponse(UI / "index.html")


@app.post("/api/calls")
async def start_call(body: NewCall) -> dict[str, Any]:
    calls: Calls = app.state.calls
    call_id = f"chat-{uuid.uuid4().hex[:12]}"
    calls.open.add(call_id)
    result = await app.state.conversation.start_call(call_id, (body.caller or "").strip() or None)
    return calls.answer(call_id, result)


@app.post("/api/calls/{call_id}/turns")
async def take_turn(call_id: str, body: Turn) -> dict[str, Any]:
    calls: Calls = app.state.calls
    if call_id not in calls.open:
        raise HTTPException(404, "call not found or ended")
    result = await app.state.conversation.handle_turn(call_id, body.text.strip())
    return calls.answer(call_id, result)


@app.delete("/api/calls/{call_id}")
async def end_call(call_id: str) -> dict[str, str]:
    calls: Calls = app.state.calls
    if call_id in calls.open:
        await app.state.conversation.end_call(call_id)
    calls.forget(call_id)
    return {"call_id": call_id, "status": "ended"}


def main() -> None:
    load_dotenv()
    uvicorn.run(app, host=env_str("CHAT_UI_HOST", "127.0.0.1"), port=env_int("CHAT_UI_PORT", 8090))


if __name__ == "__main__":
    main()
