from __future__ import annotations

import re

import yaml

from test_profile_contract import REPO_ROOT, _RENDER_CONTEXT, _jinja_env
DEFAULT_API_SERVER_KEY = "default-api-server-fixture"
GATEWAY_API_SERVER_KEY = "gateway-api-server-fixture"


def _resolve_gateway_api_server_key(
    identity: str, secrets: dict[str, str], env: dict[str, str] | None = None
) -> str:
    settings = yaml.safe_load(
        (
            REPO_ROOT
            / "inventory/group_vars/hermes_agent_group/00-agent-settings.yml"
        ).read_text()
    )
    prefix = re.sub(r"[^A-Za-z0-9]", "_", identity).upper()
    return _jinja_env().from_string(settings["hermes_agent_api_server_key"]).render(
        hermes_agent_bao=secrets,
        hermes_agent_env_prefix=prefix,
        lookup=lambda plugin, name: (env or {}).get(name, "") if plugin == "env" else "",
    )


def _env_values(rendered: str) -> dict[str, str]:
    return dict(
        line.split("=", 1)
        for line in rendered.splitlines()
        if "=" in line and not line.startswith("#")
    )


def _render_profile_env(profile: dict, eval_api_server_key: str, **overrides) -> str:
    context = dict(_RENDER_CONTEXT)
    profile_key = f"hermes_{profile['name'].replace('-', '_')}_llm_router_key"
    profile_secrets = {profile_key: "router-key-fixture"}
    if profile.get("locked", False):
        profile_secrets[
            f"hermes_{profile['name'].replace('-', '_')}_api_server_key"
        ] = f"{profile['name']}-api-server-fixture"
    context.update(
        bao_apps_secrets=profile_secrets,
        hermes_agent_eval_api_server_key=eval_api_server_key,
        hermes_agent_api_server_key=DEFAULT_API_SERVER_KEY,
        hermes_agent_owned_mcp_slugs=[],
        hermes_agent_splunk_access=True,
        hermes_agent_splunk_mcp_url="splunk-url-fixture",
        hermes_agent_splunk_mcp_token="splunk-token-fixture",
        hermes_agent_slack_bot_token="slack-bot-fixture",
        hermes_agent_slack_app_token="slack-app-fixture",
        hermes_agent_slack_allowed_users="slack-users-fixture",
        hermes_agent_slack_home_channel="slack-channel-fixture",
        hermes_agent_slack_home_channel_name="slack-name-fixture",
        hermes_agent_zammad_url="zammad-url-fixture",
        hermes_agent_zammad_api_token="zammad-token-fixture",
        hermes_agent_github_read_token="github-token-fixture",
        hermes_agent_homeassistant_enabled=True,
        hermes_agent_homeassistant_token="homeassistant-token-fixture",
        hermes_agent_homeassistant_url="homeassistant-url-fixture",
        hermes_agent_homeassistant_home_channel="homeassistant-channel-fixture",
        hermes_agent_homeassistant_entity_denylist="homeassistant-entities-fixture",
    )
    context.update(overrides)
    return _jinja_env().get_template("hermes-env-profile.j2").render(
        hermes_agent_profile=profile, **context
    )


def test_gateway_reads_generated_lowercase_identity_key() -> None:
    assert _resolve_gateway_api_server_key(
        "hermes-private",
        {"hermes_private_api_server_key": GATEWAY_API_SERVER_KEY},
        {"HERMES_PRIVATE_API_SERVER_KEY": "env-api-server-fixture"},
    ) == GATEWAY_API_SERVER_KEY


def test_gateway_prefers_legacy_uppercase_field_before_lowercase_and_environment() -> None:
    assert _resolve_gateway_api_server_key(
        "hermes-private",
        {
            "HERMES_PRIVATE_API_SERVER_KEY": "legacy-api-server-fixture",
            "hermes_private_api_server_key": GATEWAY_API_SERVER_KEY,
        },
        {"HERMES_PRIVATE_API_SERVER_KEY": "env-api-server-fixture"},
    ) == "legacy-api-server-fixture"


def test_gateway_uses_identity_environment_fallback_after_generated_field() -> None:
    assert _resolve_gateway_api_server_key(
        "hermes-private", {}, {"HERMES_PRIVATE_API_SERVER_KEY": "env-api-server-fixture"}
    ) == "env-api-server-fixture"
