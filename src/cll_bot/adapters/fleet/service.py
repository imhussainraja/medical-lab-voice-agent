from __future__ import annotations

from typing import Self

from cll_bot.adapters.fleet.config import FleetConfig
from cll_bot.adapters.fleet.http import FleetClient


class FleetService:
    """Base for every Fleet adapter: owns one FleetClient built from the FLEET_* settings."""

    def __init__(self, client: FleetClient) -> None:
        self._client = client

    @classmethod
    def from_env(cls) -> Self:
        config = FleetConfig.from_env()
        return cls(FleetClient(config, config.base_url))

    async def close(self) -> None:
        await self._client.close()
