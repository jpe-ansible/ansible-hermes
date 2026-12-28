from __future__ import annotations

from ansible.inventory.manager import InventoryManager
from ansible.parsing.dataloader import DataLoader
from ansible.vars.manager import VariableManager
import yaml

from _collection_files import REPO_ROOT
from test_owned_mcp_servers import _config_context
from test_profile_contract import _defaults, _effective, _jinja_env


UPSTREAM_TOOLSETS = {
    "web",
    "browser",
    "terminal",
    "file",
    "code_execution",
    "vision",
    "video",
    "image_gen",
    "video_gen",
    "x_search",
    "tts",
    "stt",
    "skills",
    "todo",
    "kanban",
    "memory",
    "context_engine",
    "session_search",
    "connections",
    "clarify",
    "delegation",
    "cronjob",
    "discord",
    "discord_admin",
    "computer_use",
}


def test_hermes_hub_has_no_enabled_toolsets() -> None:
    loader = DataLoader()
    inventory = InventoryManager(loader=loader, sources=[str(REPO_ROOT / "inventory/hosts.yml")])
    inventory.add_group("hermes_agent_group")
    inventory.add_host("hermes-hub", group="hermes_agent_group")
    hub_host = inventory.get_host("hermes-hub")
    hub_vars = VariableManager(loader=loader, inventory=inventory).get_vars(host=hub_host)
    host_vars = yaml.safe_load((REPO_ROOT / "inventory/host_vars/hermes-hub.yml").read_text())

    assert {key: hub_vars[key] for key in host_vars} == host_vars
    capabilities = host_vars["hermes_agent_capabilities"]
    assert capabilities["operational_profiles"] is False
    assert capabilities["shared_github"] is False
    assert capabilities["memory_gateway"] is False
    assert capabilities["own_view_mcp"] is True
    assert capabilities["own_view_slack"] is True
    assert capabilities["slack_scheduling"] is False
    assert capabilities["kanban"] is False
    assert host_vars["hermes_agent_profiles"] == []
    assert host_vars["hermes_agent_profiles_selected"] == []
    assert host_vars["hermes_agent_profiles_forced_off"] is True
    assert host_vars["hermes_agent_isolated"] is False
    assert host_vars["hermes_agent_direct_cron_jobs"] == []
    assert host_vars["hermes_agent_direct_cron_reconcile_runs"] is False
    assert "own_skills_category" not in capabilities
    assert host_vars["hermes_agent_research_enabled"] is False
    assert host_vars["hermes_agent_github_org_tokens_enabled"] is False
    assert host_vars["hermes_agent_kanban_digest_enabled"] is False
    assert host_vars["hermes_agent_a2a_inbound_enabled"] is False
    assert host_vars["hermes_agent_a2a_delegation_enabled"] is False
    assert host_vars["hermes_agent_a2a_peers"] == []

    template_fixtures = {
        "hermes_agent_api_server_key": "test-api-server-key",
        "hermes_agent_webapp_enabled": True,
        "hermes_agent_dashboard_public_url": "https://hub.example.invalid",
        "hermes_agent_dashboard_oidc_issuer": "https://auth.example.invalid",
        "hermes_agent_dashboard_oidc_client_id": "hermes-hub-dashboard",
        "hermes_agent_webapp_port": 8080,
        "hermes_agent_webapp_trusted_proxies": [],
        "hermes_agent_is_isolated": False,
        "hermes_agent_kanban_max_in_progress": _effective("hermes_agent_kanban_max_in_progress"),
        "hermes_agent_kanban_max_in_progress_per_profile": _effective(
            "hermes_agent_kanban_max_in_progress_per_profile"
        ),
        "hermes_agent_api_max_concurrent_runs": _effective("hermes_agent_api_max_concurrent_runs"),
    }
    role_defaults = _defaults()
    template_env = _jinja_env()

    def platform_lists(agent_capabilities: dict) -> dict:
        list_context = {
            "hermes_agent_a2a_peers": [],
            "hermes_agent_api_server_toolsets": role_defaults["hermes_agent_api_server_toolsets"],
            "hermes_agent_capabilities": agent_capabilities,
        }
        scheduling = yaml.safe_load(
            template_env.from_string(str(role_defaults["hermes_agent_slack_scheduling_toolsets"]))
            .render(**list_context)
        )
        list_context["hermes_agent_slack_scheduling_toolsets"] = scheduling
        return {
            "hermes_agent_cron_toolsets": yaml.safe_load(
                template_env.from_string(str(role_defaults["hermes_agent_cron_toolsets"]))
                .render(**list_context)
            ),
            "hermes_agent_slack_toolsets": yaml.safe_load(
                template_env.from_string(str(role_defaults["hermes_agent_slack_toolsets"]))
                .render(**list_context)
            ),
        }

    context = _config_context("hermes-hub")
    context.update(host_vars)
    context.update(template_fixtures)
    context.update(platform_lists(capabilities))
    context["hermes_agent_api_server_toolsets"] = role_defaults["hermes_agent_api_server_toolsets"]
    rendered = yaml.safe_load(_jinja_env().get_template("config.yaml.j2").render(**context))
    disabled = set(rendered["agent"]["disabled_toolsets"])
    platform_toolsets = rendered["platform_toolsets"]
    assert UPSTREAM_TOOLSETS <= disabled
    assert all(set(toolsets) <= disabled for toolsets in platform_toolsets.values())
    assert "mcp_servers" not in rendered
    assert "slack" not in rendered.get("platforms", {})
    assert rendered.get("a2a_agents", []) == []
    assert rendered["webapp"]["enabled"] is True
    assert rendered["dashboard"]["oauth"]["provider"] == "self-hosted"
    assert rendered["dashboard"]["oauth"]["self_hosted"]["issuer"]
    assert rendered["dashboard"]["oauth"]["self_hosted"]["client_id"]
    assert "openid" in rendered["dashboard"]["oauth"]["self_hosted"]["scopes"]

    slack_context = dict(context)
    slack_context["hermes_agent_slack_bot_token"] = "test-slack-token"
    slack_rendered = yaml.safe_load(
        _jinja_env().get_template("config.yaml.j2").render(**slack_context)
    )
    assert set(slack_rendered["platform_toolsets"]["slack"]) <= disabled

    normal_context = _config_context("hermes")
    normal_context.update(template_fixtures)
    normal_context["hermes_agent_is_isolated"] = False
    normal_context["hermes_agent_capabilities"] = role_defaults["hermes_agent_capabilities_by_identity"]["hermes"]
    normal_context.update(platform_lists(normal_context["hermes_agent_capabilities"]))
    normal_context["hermes_agent_api_server_toolsets"] = role_defaults["hermes_agent_api_server_toolsets"]
    normal = yaml.safe_load(_jinja_env().get_template("config.yaml.j2").render(**normal_context))
    assert "terminal" not in normal["agent"]["disabled_toolsets"]
