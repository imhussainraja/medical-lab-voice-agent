from __future__ import annotations

import pytest

from cll_bot.adapters.livekit_agents.config import AgentLlmConfig
from cll_bot.adapters.livekit_agents.model import extra_body
from cll_bot.adapters.memory.conversation import EchoConversation
from cll_bot.config.container import Container
from cll_bot.config.settings import DEFAULT_ADAPTERS, Settings
from cll_bot.core.env import env_int, env_str


def test_container_builds_registered_adapter():
    container = Container(Settings(adapters={"conversation": "echo"}))

    assert isinstance(container.conversation(), EchoConversation)


def test_cll_forms_is_the_default_conversation():
    assert Settings().adapters["conversation"] == "cll_forms"


async def test_a_conversation_gets_the_ports_it_needs_and_the_call_log_and_feed(fleet_env):
    fleet_env.setenv("LLM_BASE_URL", "http://llm.test/v1")
    fleet_env.setenv("FLEET_BEARER_TOKEN", "token-value")
    settings = Settings(adapters={**DEFAULT_ADAPTERS, "call_log": "memory", "call_feed": "memory"})

    conversation = Container(settings).conversation()

    assert len(conversation.listeners) == 2
    assert len(conversation.owned) == 3  # the call log, the call feed and the lab's ports
    await conversation.close()


def test_agent_llm_settings_come_from_env(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://space.test/v1")
    monkeypatch.setenv("LLM_API_KEY", "hf_secret")
    monkeypatch.setenv("LLM_THINKING", "yes")
    monkeypatch.delenv("LLM_REASONING_EFFORT", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)  # .env may name a local model

    config = AgentLlmConfig.from_env()

    assert config.base_url == "https://space.test/v1" and config.thinking
    assert config.model == "Qwen/Qwen3.5-4B"
    assert "hf_secret" not in repr(config)
    assert config.reasoning_effort == ""


def test_reasoning_effort_is_sent_only_when_set(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    plain = AgentLlmConfig(base_url="http://llm.test/v1")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "none")

    ollama = AgentLlmConfig.from_env()

    assert "reasoning_effort" not in extra_body(plain)  # vLLM on the Space: as before
    assert extra_body(ollama) == {
        "top_k": 20,
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "none",
    }


def test_container_rejects_unknown_adapter():
    with pytest.raises(ValueError, match="No adapter 'nope'"):
        Container(Settings(adapters={"conversation": "nope"})).build("conversation")


def test_settings_read_adapter_choice_from_env(monkeypatch):
    monkeypatch.setenv("ADAPTER_TTS", "other")
    assert Settings.from_env().adapters["tts"] == "other"


def test_env_required_and_defaults(monkeypatch):
    monkeypatch.delenv("CLL_TEST_VAR", raising=False)
    with pytest.raises(RuntimeError, match="CLL_TEST_VAR"):
        env_str("CLL_TEST_VAR")
    assert env_str("CLL_TEST_VAR", "") == ""
    monkeypatch.setenv("CLL_TEST_VAR", "7")
    assert env_int("CLL_TEST_VAR", 1) == 7
