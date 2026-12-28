from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from agent_calls import Made, build
from cll_fakes import ports as cll_ports
from scripted_llm import Answer

from cll_bot.adapters.livekit_agents.cll.conversation import CllFormsConversation
from cll_bot.adapters.livekit_agents.conversation import AgentConversation

FLEET_REQUIRED = {
    "FLEET_BASE_URL": "https://fleet.test/api/v1",
    "FLEET_REPORTS_BASE_URL": "https://reports.test/api/v1",
    "FLEET_TOKEN_URL": "https://auth.test/token",
    "FLEET_AUTH_URL": "https://auth.test/authorize",
    "FLEET_CLIENT_ID": "client",
    "FLEET_CLIENT_SECRET": "s3cret-value",
}
FLEET_OPTIONAL = ("FLEET_GRANT_TYPE", "FLEET_SCOPE", "FLEET_BEARER_TOKEN", "FLEET_TIMEOUT_S")


@pytest.fixture
def fleet_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Fleet settings with made-up values (the optional ones unset)."""
    for name in FLEET_OPTIONAL:
        monkeypatch.delenv(name, raising=False)
    for name, value in FLEET_REQUIRED.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


@pytest.fixture
async def make() -> AsyncIterator[Callable[..., Made]]:
    """Build conversations on a scripted LLM (`conversation=` picks the kind, `ports` its other ports:
    by default the forms conversation on the fake lab data); closed after the test."""
    made: list[AgentConversation] = []

    def build_one(
        *answers: Answer, conversation: type[AgentConversation] = CllFormsConversation, **ports: Any
    ) -> Made:
        result = build(conversation, *answers, **(ports or cll_ports()))
        made.append(result[0])
        return result

    yield build_one
    for conversation in made:
        await conversation.close()
