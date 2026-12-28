"""Create the softphone inbound trunk and the room-per-caller dispatch rule. Safe to re-run.

Usage: python scripts/setup_sip.py
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Protocol

from dotenv import load_dotenv
from livekit import api

from cll_bot.core.env import env_str

TRUNK_NAME = "softphone-inbound"
RULE_NAME = "room-per-caller"
ROOM_PREFIX = "call-"


class Named(Protocol):
    name: str


def find_by_name(items: Iterable[Named], name: str) -> Named | None:
    return next((item for item in items if item.name == name), None)


def csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


async def ensure_trunk(lk: api.LiveKitAPI) -> str:
    existing = find_by_name(
        (await lk.sip.list_inbound_trunk(api.ListSIPInboundTrunkRequest())).items, TRUNK_NAME
    )
    if existing:
        print(f"trunk exists: {existing.sip_trunk_id} numbers={list(existing.numbers)}")
        return existing.sip_trunk_id
    trunk = await lk.sip.create_inbound_trunk(
        api.CreateSIPInboundTrunkRequest(
            trunk=api.SIPInboundTrunkInfo(
                name=TRUNK_NAME,
                numbers=csv(env_str("SIP_NUMBERS", "1000")),
                allowed_addresses=csv(env_str("SIP_ALLOWED_ADDRESSES", "")),
            )
        )
    )
    print(f"trunk created: {trunk.sip_trunk_id} numbers={list(trunk.numbers)}")
    return trunk.sip_trunk_id


async def ensure_dispatch_rule(lk: api.LiveKitAPI, trunk_id: str) -> None:
    existing = find_by_name(
        (await lk.sip.list_dispatch_rule(api.ListSIPDispatchRuleRequest())).items, RULE_NAME
    )
    if existing:
        print(f"dispatch rule exists: {existing.sip_dispatch_rule_id}")
        return
    rule = await lk.sip.create_dispatch_rule(
        api.CreateSIPDispatchRuleRequest(
            dispatch_rule=api.SIPDispatchRuleInfo(
                name=RULE_NAME,
                trunk_ids=[trunk_id],
                rule=api.SIPDispatchRule(
                    dispatch_rule_individual=api.SIPDispatchRuleIndividual(room_prefix=ROOM_PREFIX)
                ),
                room_config=api.RoomConfiguration(
                    agents=[api.RoomAgentDispatch(agent_name=env_str("AGENT_NAME", "cll-bot"))]
                ),
            )
        )
    )
    print(f"dispatch rule created: {rule.sip_dispatch_rule_id}")


async def main() -> None:
    load_dotenv()
    async with api.LiveKitAPI() as lk:
        await ensure_dispatch_rule(lk, await ensure_trunk(lk))


if __name__ == "__main__":
    asyncio.run(main())
