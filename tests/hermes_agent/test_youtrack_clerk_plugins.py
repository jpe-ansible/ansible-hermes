from __future__ import annotations

import ast

import yaml

from test_eval_profile_api_server_key import _env_values, _render_profile_env
from test_profile_contract import REPO_ROOT, _jinja_env, _profiles


def _secret_field(descriptor: dict) -> str:
    return _jinja_env().filters["dryvist.homelab.secret_path"](descriptor, form="field")


def _roster_domains() -> dict:
    return yaml.safe_load(
        (REPO_ROOT / "inventory/group_vars/all/openbao_secrets/11-roster-domains.yml").read_text()
    )


def _youtrack_url_path() -> dict:
    return _roster_domains()["openbao_secrets_youtrack_url_path"]


def _hermes_extra_paths(enabled: bool) -> list[dict]:
    rendered = _jinja_env().from_string(
        str(_roster_domains()["openbao_secrets_agent_extra_paths"]["hermes"])
    ).render(
        hermes_youtrack_clerk_plugins_enabled=enabled,
        openbao_secrets_youtrack_url_path=_youtrack_url_path(),
    )
    return ast.literal_eval(rendered.strip())


def _render_clerk_env(enabled: bool, bao: dict[str, str], profile: dict | None = None) -> dict[str, str]:
    selected_profile = profile or next(p for p in _profiles() if p["name"] == "youtrack-clerk")
    rendered = _render_profile_env(
        selected_profile,
        "eval-api-server-fixture",
        hermes_youtrack_clerk_plugins_enabled=enabled,
        hermes_agent_bao=bao,
        hermes_agent_slack_allowed_users="U-OPERATOR,U-OTHER",
        openbao_secrets_youtrack_url_path=_youtrack_url_path(),
    )
    return _env_values(rendered)


def test_clerk_secret_paths_are_fetched_only_when_the_switch_is_on() -> None:
    base = [
        {"config": True, "service": "slack", "instance": "hermes"},
        {"path": "apps/hermes-gw", "optional": True},
    ]
    gated = [
        {"zone": "int", "service": "youtrack", "instance": "youtrack-clerk", "access": "rw"},
        {"zone": "ext-slack", "service": "youtrack-clerk", "instance": "main", "access": "rw"},
        {"config": True, "service": "slack", "instance": "youtrack-clerk"},
        _youtrack_url_path(),
    ]

    assert _hermes_extra_paths(False) == base
    assert _hermes_extra_paths(True) == base + gated


def test_clerk_env_reads_only_its_seeded_leaves_and_stays_blank_elsewhere() -> None:
    url_descriptor = {
        **_youtrack_url_path(),
        "setting": "URL",
    }
    token_descriptor = {
        "zone": "int",
        "service": "youtrack",
        "instance": "youtrack-clerk",
        "access": "rw",
        "kind": "API_TOKEN",
    }
    bot_token_descriptor = {
        "zone": "ext-slack",
        "service": "youtrack-clerk",
        "instance": "main",
        "access": "rw",
        "kind": "BOT_TOKEN",
    }
    leaf_values = {
        _secret_field(url_descriptor): "https://youtrack.example.test",
        _secret_field(token_descriptor): "leaf-api-token",
        _secret_field(bot_token_descriptor): "leaf-bot-token",
        "SLACK_YOUTRACK_CLERK_HOME_CHANNEL": "C_APPROVALS",
        "SLACK_BOT_TOKEN": "generic-slack-bot-token",
    }
    clerk_off = _render_clerk_env(False, leaf_values)

    assert clerk_off["YOUTRACK_TOKEN"] == ""
    assert clerk_off["SLACK_BOT_TOKEN"] == ""
    assert clerk_off["YOUTRACK_URL"] == ""
    assert clerk_off["YOUTRACK_APPROVALS_CHANNEL"] == ""
    assert clerk_off["YOUTRACK_APPROVER_USER"] == ""

    clerk_on = _render_clerk_env(True, leaf_values)
    assert clerk_on["YOUTRACK_URL"] == "https://youtrack.example.test"
    assert clerk_on["YOUTRACK_TOKEN"] == "leaf-api-token"
    assert clerk_on["SLACK_BOT_TOKEN"] == "leaf-bot-token"
    assert clerk_on["YOUTRACK_APPROVALS_CHANNEL"] == "C_APPROVALS"
    assert clerk_on["YOUTRACK_APPROVER_USER"] == "U-OPERATOR"
    assert clerk_on["SLACK_APP_TOKEN"] == ""

    orchestrator = next(p for p in _profiles() if p["name"] == "orchestrator")
    orchestrator_on = _render_clerk_env(True, leaf_values, profile=orchestrator)
    assert all(
        orchestrator_on[name] == ""
        for name in (
            "YOUTRACK_URL",
            "YOUTRACK_TOKEN",
            "SLACK_BOT_TOKEN",
            "YOUTRACK_APPROVALS_CHANNEL",
            "YOUTRACK_APPROVER_USER",
        )
    )


def test_clerk_plugins_get_the_rest_base_url_without_the_mcp_suffix() -> None:
    url_field = _secret_field({**_youtrack_url_path(), "setting": "URL"})
    leaves = {
        _secret_field(
            {"zone": "int", "service": "youtrack", "instance": "youtrack-clerk", "access": "rw", "kind": "API_TOKEN"}
        ): "leaf-api-token",
        _secret_field(
            {"zone": "ext-slack", "service": "youtrack-clerk", "instance": "main", "access": "rw", "kind": "BOT_TOKEN"}
        ): "leaf-bot-token",
        "SLACK_YOUTRACK_CLERK_HOME_CHANNEL": "C_APPROVALS",
    }
    for stored in (
        "https://youtrack.example.test/mcp",
        "https://youtrack.example.test/mcp/",
        "https://youtrack.example.test",
        "https://youtrack.example.test/",
    ):
        env = _render_clerk_env(True, {**leaves, url_field: stored})
        assert env["YOUTRACK_URL"] == "https://youtrack.example.test", stored
