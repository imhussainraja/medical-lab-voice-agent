"""LiveKit worker entry point.

Run: python -m cll_bot.apps.voice_worker dev   (or `start` in production)
"""

from __future__ import annotations

from dotenv import load_dotenv
from livekit.agents import JobContext, WorkerOptions, cli

from cll_bot.adapters.livekit.worker import handle_call, prewarm
from cll_bot.config.container import Container
from cll_bot.core.env import env_str

load_dotenv()

# Import the call's adapters now, on the main thread: a LiveKit plugin they use (the agents' LLM)
# refuses to register in a call's job thread.
PORTS = ("conversation", "call_log", "call_feed", "stt", "tts")
_container = Container.from_env()
for _port in PORTS:
    _container.load(_port)


async def entrypoint(ctx: JobContext) -> None:
    container = Container.from_env()
    await handle_call(ctx, container.conversation(), container.build("stt"), container.build("tts"))


def main() -> None:
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint, prewarm_fnc=prewarm, agent_name=env_str("AGENT_NAME", "cll-bot")
        )
    )


if __name__ == "__main__":
    main()
