"""The LLM every call's session shares, on its own HTTP client."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import openai
from livekit.agents import APIConnectOptions, SessionConnectOptions, llm
from livekit.plugins import openai as lk_openai

from cll_bot.adapters.livekit_agents.config import AgentLlmConfig

NO_KEY = "none"  # the OpenAI client needs some key; a server without one ignores it
SYSTEM_ROLES = ("system", "developer")
INSTRUCTION = "[Instruction, not said by the user] "  # marks a system message sent as a user message
GO_ON = "Go on."
STREAM_END = b"[DONE]"  # the last event of an OpenAI-style streamed answer


def system_first(chat_ctx: llm.ChatContext) -> llm.ChatContext:
    """The chat with one system message, first, and at least one user message.

    Qwen3.5's chat template refuses a system message anywhere but first ("System message must be at the
    beginning") and a chat without a user message ("No user query found in messages"). LiveKit sends both:
    instructions for one reply, notes a task adds to its context, the greeting before the caller speaks.
    Every system message after the first becomes a user message marked as an instruction.
    """
    items: list[llm.ChatItem] = []
    for item in chat_ctx.items:
        if item.type == "message" and item.role in SYSTEM_ROLES and items:
            item = llm.ChatMessage(
                id=item.id,
                role="user",
                content=[INSTRUCTION + (item.text_content or "")],
                created_at=item.created_at,
            )
        items.append(item)
    if not any(item.type == "message" and item.role == "user" for item in items):
        items.append(llm.ChatMessage(role="user", content=[INSTRUCTION + GO_ON]))
    return llm.ChatContext(items)


class SystemFirstLLM(lk_openai.LLM):
    """LiveKit's OpenAI plugin for servers whose chat template takes one system message, first."""

    def chat(self, *, chat_ctx: llm.ChatContext, **kwargs: Any) -> llm.LLMStream:
        return super().chat(chat_ctx=system_first(chat_ctx), **kwargs)


class _Released(httpx.AsyncByteStream):
    """A response body that calls `release` once: at the stream's end marker, at its end, or when it is
    closed. The OpenAI client stops reading at `data: [DONE]` and does not close the response."""

    def __init__(self, stream: httpx.AsyncByteStream, release: Callable[[], None]) -> None:
        self._stream = stream
        self._release: Callable[[], None] | None = release

    async def __aiter__(self) -> AsyncIterator[bytes]:
        tail = b""  # the end marker may be split over two chunks
        async for chunk in self._stream:
            if STREAM_END in tail + chunk:
                self._done()
            tail = chunk[-len(STREAM_END) :]
            yield chunk
        self._done()

    async def aclose(self) -> None:
        try:
            await self._stream.aclose()
        finally:
            self._done()

    def _done(self) -> None:
        if self._release is not None:
            self._release, release = None, self._release
            release()


class CountingTransport(httpx.AsyncBaseTransport):
    """Counts the requests in flight, each until its (streamed) response is closed.

    LiveKit also calls the LLM outside any reply (a TaskGroup sums up its chat when it ends) and shows
    no sign of it; a turn must not end while such a request runs.
    """

    def __init__(self, inner: httpx.AsyncBaseTransport) -> None:
        self._inner = inner
        self.in_flight = 0
        self.changed = time.monotonic()  # when a request last started or ended

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self._count(1)
        try:
            response = await self._inner.handle_async_request(request)
        except BaseException:
            self._count(-1)
            raise
        if isinstance(response.stream, httpx.ByteStream):  # the whole body is already here
            self._count(-1)
        else:
            response.stream = _Released(response.stream, lambda: self._count(-1))
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()

    def _count(self, step: int) -> None:
        self.in_flight += step
        self.changed = time.monotonic()


def extra_body(config: AgentLlmConfig) -> dict[str, Any]:
    """The request's fields beyond OpenAI's own: Qwen3.5's sampling and its thinking switch, which vLLM reads
    from the chat template and Ollama from `reasoning_effort`."""
    extra: dict[str, Any] = {
        "top_k": config.top_k,
        "chat_template_kwargs": {"enable_thinking": config.thinking},
    }
    if config.reasoning_effort:
        extra["reasoning_effort"] = config.reasoning_effort
    return extra


class AgentLlm:
    """The LLM over an OpenAI-compatible server. Close it after its calls end.

    `transport` replaces the network, for tests.
    """

    def __init__(self, config: AgentLlmConfig, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.requests = CountingTransport(transport or httpx.AsyncHTTPTransport())
        self._client = openai.AsyncClient(
            api_key=config.api_key or NO_KEY,
            base_url=config.base_url,
            max_retries=0,  # LiveKit retries (max_retry)
            http_client=httpx.AsyncClient(transport=self.requests),
        )
        self.llm = SystemFirstLLM(
            model=config.model,
            client=self._client,
            temperature=config.temperature,
            top_p=config.top_p,
            parallel_tool_calls=False,  # one tool at a time: two handoffs at once cannot both happen
            extra_body=extra_body(config),
        )
        self.conn_options = SessionConnectOptions(
            llm_conn_options=APIConnectOptions(max_retry=config.max_retry, timeout=config.timeout_s)
        )

    async def aclose(self) -> None:
        await self.llm.aclose()
        await self._client.close()
