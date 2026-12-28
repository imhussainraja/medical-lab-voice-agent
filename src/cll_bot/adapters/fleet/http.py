"""Generic, typed calls to the Fleet HTTP APIs.

An Endpoint names the method, the path template, the request and response types, and how the
API spells field names on the wire (Fleet services differ: camelCase or snake_case). Request and
response types are plain dataclasses with snake_case fields; keys are renamed here, so models
never repeat field names as aliases. Adding an API is one request dataclass and one Endpoint
constant (see endpoints.py).
"""

from __future__ import annotations

import json
import string
from collections.abc import Callable, Generator
from dataclasses import dataclass
from functools import cached_property
from typing import Any, Generic, TypeVar
from urllib.parse import quote

import httpx
from pydantic import TypeAdapter
from pydantic.alias_generators import to_camel, to_snake

from cll_bot.adapters.fleet.config import FleetConfig
from cll_bot.core.errors import EndpointError

RequestT = TypeVar("RequestT")
ResponseT = TypeVar("ResponseT")

USER_AGENT = "cll-bot/0.1"  # Cloudflare in front of Fleet rejects some default client signatures
BODYLESS_METHODS = frozenset({"GET", "DELETE"})

# Fleet camelCase names that are not the camelCase form of our field name.
CAMEL_EXCEPTIONS = {"father_husband_name": "fhname"}
CAMEL_EXCEPTIONS_REVERSED = {wire: name for name, wire in CAMEL_EXCEPTIONS.items()}


@dataclass(frozen=True)
class WireCase:
    """How an API spells our snake_case field names in its JSON and query parameters."""

    to_wire: Callable[[str], str]
    from_wire: Callable[[str], str]


def _same(name: str) -> str:
    return name


CAMEL_CASE = WireCase(
    to_wire=lambda name: CAMEL_EXCEPTIONS.get(name, to_camel(name)),
    from_wire=lambda wire: CAMEL_EXCEPTIONS_REVERSED.get(wire, to_snake(wire)),
)
SNAKE_CASE = WireCase(to_wire=_same, from_wire=_same)


def rename_keys(value: Any, rename: Callable[[str], str]) -> Any:
    """Rename every object key in decoded JSON, at any depth."""
    if isinstance(value, dict):
        return {rename(key): rename_keys(item, rename) for key, item in value.items()}
    if isinstance(value, list):
        return [rename_keys(item, rename) for item in value]
    return value


@dataclass(frozen=True)
class Endpoint(Generic[RequestT, ResponseT]):
    """One Fleet API. Path placeholders name request fields; other fields go to the query or body."""

    method: str
    path: str  # e.g. "/services/searchpatient/{phone}"
    request: type[RequestT]
    response: Any  # the response type, e.g. list[Patient]
    wire_case: WireCase = CAMEL_CASE

    @cached_property
    def _path_fields(self) -> frozenset[str]:
        return frozenset(name for _, name, _, _ in string.Formatter().parse(self.path) if name)

    @cached_property
    def _request_adapter(self) -> TypeAdapter[RequestT]:
        return TypeAdapter(self.request)

    @cached_property
    def _response_adapter(self) -> TypeAdapter[ResponseT]:
        return TypeAdapter(self.response)

    def build(self, request: RequestT) -> dict[str, Any]:
        """Keyword arguments for httpx.AsyncClient.request()."""
        values = self._request_adapter.dump_python(request, mode="json")
        path = self.path.format(**{name: quote(str(values[name]), safe="") for name in self._path_fields})
        rest = rename_keys(
            {
                name: value
                for name, value in values.items()
                if name not in self._path_fields and value is not None
            },
            self.wire_case.to_wire,
        )
        kwargs: dict[str, Any] = {"method": self.method, "url": path}
        if rest:
            kwargs["params" if self.method in BODYLESS_METHODS else "json"] = rest
        return kwargs

    def parse(self, content: bytes) -> ResponseT:
        """Raises ValueError (bad JSON or a pydantic ValidationError) when the shape is unexpected."""
        return self._response_adapter.validate_python(
            rename_keys(json.loads(content), self.wire_case.from_wire)
        )

    def __str__(self) -> str:
        # The template, not the filled path, so phone numbers and ids stay out of error messages.
        return f"Fleet {self.method} {self.path}"


class BearerAuth(httpx.Auth):
    def __init__(self, token: str) -> None:
        if not token:
            raise ValueError("FLEET_BEARER_TOKEN is required")
        self._header = f"Bearer {token}"

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        request.headers["Authorization"] = self._header
        yield request


class FleetClient:
    """One HTTP connection pool to a Fleet base URL. Every failure surfaces as EndpointError."""

    def __init__(
        self, config: FleetConfig, base_url: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._http = httpx.AsyncClient(
            base_url=base_url,
            auth=BearerAuth(config.bearer_token),
            timeout=config.timeout_s,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
            transport=transport,
        )

    async def call(self, endpoint: Endpoint[RequestT, ResponseT], request: RequestT) -> ResponseT:
        try:
            response = await self._http.request(**endpoint.build(request))
        except httpx.HTTPError as e:
            raise EndpointError(f"{endpoint}: {type(e).__name__}: {e}") from e
        if response.is_error:
            raise EndpointError(f"{endpoint}: HTTP {response.status_code}: {response.text[:200]}")
        try:
            return endpoint.parse(response.content)
        except ValueError as e:
            raise EndpointError(f"{endpoint}: unexpected response: {e}") from e

    async def close(self) -> None:
        await self._http.aclose()
