"""Settings for the LLM that drives the agents, and for each turn of a call."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Self

from cll_bot.core.env import env_bool, env_float, env_int, env_str


@dataclass(frozen=True)
class AgentLlmConfig:
    """Any OpenAI-compatible chat API with tool calling; now Qwen3.5-4B on vLLM in the HF Space
    `your-org/cll-llm-vllm` (deploy/hf_vllm). `model` must be the model the Space serves.
    """

    base_url: str  # ends in /v1
    model: str = "Qwen/Qwen3.5-4B"
    api_key: str = field(default="", repr=False)  # HF access token for a private Space, or the server's key
    # Low for steadier Urdu (the user, 2026-11-24). Qwen3.5 advises 0.7 without thinking and warns that
    # 0 (greedy decoding) can repeat itself.
    temperature: float = 0.2
    top_p: float = 0.8
    top_k: int = 20
    thinking: bool = False  # Qwen3.5 thinks before answering by default; a caller cannot wait for it
    # Sent as `reasoning_effort` when set. vLLM turns thinking off through `thinking`; Ollama ignores that and
    # needs "none" here. Empty: not sent.
    reasoning_effort: str = ""
    timeout_s: float = 30.0  # per LLM request
    max_retry: int = 1  # retries of a failed LLM request

    @classmethod
    def from_env(cls) -> Self:
        return cls(
            base_url=env_str("LLM_BASE_URL"),
            model=env_str("LLM_MODEL", cls.model),
            api_key=env_str("LLM_API_KEY", cls.api_key),
            temperature=env_float("LLM_TEMPERATURE", cls.temperature),
            top_p=env_float("LLM_TOP_P", cls.top_p),
            top_k=env_int("LLM_TOP_K", cls.top_k),
            thinking=env_bool("LLM_THINKING", cls.thinking),
            reasoning_effort=env_str("LLM_REASONING_EFFORT", cls.reasoning_effort),
            timeout_s=env_float("LLM_TIMEOUT_S", cls.timeout_s),
            max_retry=env_int("LLM_MAX_RETRY", cls.max_retry),
        )


@dataclass(frozen=True)
class TurnConfig:
    max_tool_steps: int = 5  # tool calls in a row the LLM may make in one turn
    settle_s: float = 0.4  # a turn ends when the agent has been idle this long
    max_turn_s: float = 90.0  # a turn ends after this long even when the agent is still busy

    @classmethod
    def from_env(cls) -> Self:
        return cls(
            max_tool_steps=env_int("AGENT_MAX_TOOL_STEPS", cls.max_tool_steps),
            settle_s=env_float("AGENT_SETTLE_S", cls.settle_s),
            max_turn_s=env_float("AGENT_MAX_TURN_S", cls.max_turn_s),
        )
