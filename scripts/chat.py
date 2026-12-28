"""Talk to the conversation in text, without voice: type what a caller would say.

Usage: python scripts/chat.py [--caller 03001234567]
  --caller  the number the call comes from (Fleet patients and addresses are looked up for it).
            Give only a number you may look up. Without it the call has no caller number.
An empty line or Ctrl+C ends the call.
"""

from __future__ import annotations

import argparse
import asyncio
import uuid

from dotenv import load_dotenv

from cll_bot.config.container import Container
from cll_bot.core.models import TurnResult


def show(result: TurnResult) -> None:
    events = "".join(f" [{event.kind}]" for event in result.events)
    print(f"bot: {result.reply}{events}")


async def main(caller: str | None) -> None:
    load_dotenv()
    conversation = Container.from_env().conversation()
    call_id = f"chat-{uuid.uuid4().hex[:12]}"
    try:
        show(await conversation.start_call(call_id, caller))
        while text := (await asyncio.to_thread(input, "you: ")).strip():
            result = await conversation.handle_turn(call_id, text)
            show(result)
            if any(event.kind in ("hangup", "transfer") for event in result.events):
                break
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        await conversation.end_call(call_id)
        await conversation.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--caller")
    asyncio.run(main(parser.parse_args().caller))
