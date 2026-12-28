"""Fleet API settings, read from FLEET_* environment variables.

Credentials are kept out of repr() so they never reach logs or tracebacks.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cll_bot.core.env import env_float, env_str


@dataclass(frozen=True)
class FleetConfig:
    base_url: str
    reports_base_url: str
    token_url: str
    auth_url: str
    client_id: str
    client_secret: str = field(repr=False)
    grant_type: str = "authorization_code_with_pkce"
    scope: str = "profile offline_access openid"
    bearer_token: str = field(default="", repr=False)
    authorization_code: str = field(default="", repr=False)
    code_verifier: str = field(default="", repr=False)
    timeout_s: float = 10.0

    @classmethod
    def from_env(cls) -> FleetConfig:
        return cls(
            base_url=env_str("FLEET_BASE_URL"),
            reports_base_url=env_str("FLEET_REPORTS_BASE_URL"),
            token_url=env_str("FLEET_TOKEN_URL"),
            auth_url=env_str("FLEET_AUTH_URL"),
            client_id=env_str("FLEET_CLIENT_ID"),
            client_secret=env_str("FLEET_CLIENT_SECRET"),
            grant_type=env_str("FLEET_GRANT_TYPE", cls.grant_type),
            scope=env_str("FLEET_SCOPE", cls.scope),
            bearer_token=env_str("FLEET_BEARER_TOKEN", ""),
            authorization_code=env_str("FLEET_AUTHORIZATION_CODE", ""),
            code_verifier=env_str("FLEET_CODE_VERIFIER", ""),
            timeout_s=env_float("FLEET_TIMEOUT_S", cls.timeout_s),
        )
