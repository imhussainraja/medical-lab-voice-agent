from __future__ import annotations

import pytest

from cll_bot.adapters.fleet.config import FleetConfig


def test_reads_settings_and_defaults(fleet_env: pytest.MonkeyPatch):
    config = FleetConfig.from_env()

    assert (config.base_url, config.client_id, config.client_secret) == (
        "https://fleet.test/api/v1",
        "client",
        "s3cret-value",
    )
    assert (config.grant_type, config.scope, config.timeout_s) == (
        "authorization_code_with_pkce",
        "profile offline_access openid",
        10.0,
    )
    assert config.bearer_token == ""


def test_secrets_stay_out_of_repr(fleet_env: pytest.MonkeyPatch):
    fleet_env.setenv("FLEET_BEARER_TOKEN", "token-value")

    text = repr(FleetConfig.from_env())

    assert "s3cret-value" not in text
    assert "token-value" not in text


def test_client_secret_is_required(fleet_env: pytest.MonkeyPatch):
    fleet_env.delenv("FLEET_CLIENT_SECRET")

    with pytest.raises(RuntimeError, match="FLEET_CLIENT_SECRET"):
        FleetConfig.from_env()
