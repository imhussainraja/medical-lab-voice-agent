"""A scripted OpenAI-compatible chat server for tests: each request gets the next answer, streamed."""

from __future__ import annotations

import itertools
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

Answer = dict[str, Any]


def text(content: str) -> Answer:
    """The LLM says `content`."""
    return {"content": content}


def tool(tool_name: str, /, **arguments: Any) -> Answer:
    """The LLM calls the tool `tool_name` with `arguments` (which may include one called `name`)."""
    return {"tool": tool_name, "arguments": arguments}


def failure(status: int = 500) -> Answer:
    """The server answers with an HTTP error."""
    return {"status": status}


class ScriptedChat:
    """Answers /chat/completions requests in order and keeps each request body."""

    def __init__(self, *answers: Answer) -> None:
        self.answers = list(answers)
        self.requests: list[dict[str, Any]] = []
        self._ids = itertools.count(1)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        if not self.answers:
            raise AssertionError(f"no scripted answer left for request {len(self.requests)}")
        answer = self.answers.pop(0)
        if "status" in answer:
            return httpx.Response(answer["status"], json={"error": {"message": "scripted failure"}})
        events = self._events(answer)

        async def stream() -> AsyncIterator[bytes]:  # event by event, as a server sends them
            for event in events:
                yield event

        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=stream())

    def _events(self, answer: Answer) -> list[bytes]:
        if "tool" in answer:
            call = {
                "index": 0,
                "id": f"call_{next(self._ids)}",
                "type": "function",
                "function": {"name": answer["tool"], "arguments": json.dumps(answer["arguments"])},
            }
            delta, finish = {"role": "assistant", "tool_calls": [call]}, "tool_calls"
        else:
            delta, finish = {"role": "assistant", "content": answer["content"]}, "stop"
        head = {"id": "chatcmpl-test", "object": "chat.completion.chunk", "created": 0, "model": "test"}
        chunks = [
            head | {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            head | {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
        ]
        return [f"data: {json.dumps(chunk)}\n\n".encode() for chunk in chunks] + [b"data: [DONE]\n\n"]
