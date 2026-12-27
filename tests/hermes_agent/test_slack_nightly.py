"""The nightly Slack noise review is an isolated read-only scheduled profile."""

from pathlib import Path

import yaml
from jinja2 import StrictUndefined
from jinja2.nativetypes import NativeEnvironment

from _role_files import role_defaults
from _collection_files import role_dir
ROOT = Path(__file__).resolve().parents[2]
ROLE = role_dir("hermes_agent")
GROUP_VARS = ROOT / "inventory/group_vars/hermes_agent_group"
DEFAULTS = role_defaults(ROLE)
ROW = next(
    row for row in DEFAULTS["hermes_agent_direct_cron_jobs"]
    if row["name"] == "slack-nightly-noise-review"
)


def _template(value, **context):
    environment = NativeEnvironment(undefined=StrictUndefined)
    environment.filters["bool"] = lambda value: (
        value if isinstance(value, bool) else str(value).lower() in {"true", "yes", "on", "1"}
    )
    return environment.from_string(str(value)).render(**context)


def _status_context(identity, bao=None, environment=None):
    group_vars = yaml.safe_load((GROUP_VARS / "96-donna-delivery.yml").read_text())
    values = {"hermes_agent_identity": identity, "hermes_agent_bao": bao or {}}
    env = NativeEnvironment(undefined=StrictUndefined)
    env.globals["lookup"] = lambda kind, name: (environment or {}).get(name, "")
    status = env.from_string(group_vars["hermes_agent_slack_status_channel"]).render(**values)
    delivery = env.from_string(group_vars["hermes_agent_slack_nightly_deliver"]).render(
        **values, hermes_agent_slack_status_channel=status
    )
    return status, delivery


def test_nightly_row_is_disabled_without_a_status_channel():
    context = {
        "hermes_agent_slack_status_channel": "",
        "llm_router_hermes_slack_clerk_key_enabled": True,
        "hermes_agent_slack_bot_token": "fixture-bot-token",
        "hermes_agent_slack_app_token": "fixture-app-token",
    }

    assert _template(ROW["enabled"], **context) is False
    assert _status_context("hermes")[1] == "local"


def test_status_channel_prefers_hermes_openbao_then_uses_identity_scoped_env_fallback():
    assert _status_context(
        "hermes",
        bao={"SLACK_STATUS_CHANNEL": "bao-status"},
        environment={"SLACK_HERMES_STATUS_CHANNEL": "env-status"},
    ) == ("bao-status", "slack:bao-status")
    assert _status_context(
        "hermes", environment={"SLACK_HERMES_STATUS_CHANNEL": "env-status"}
    ) == ("env-status", "slack:env-status")
    assert _status_context(
        "pepper",
        bao={"SLACK_STATUS_CHANNEL": "bao-status"},
        environment={"SLACK_HERMES_STATUS_CHANNEL": "env-status"},
    ) == ("", "local")
