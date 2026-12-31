"""The hub agent loads no tool and reaches only the other agents."""

from __future__ import annotations

import ast
import subprocess

import pytest
import yaml
from ansible.inventory.manager import InventoryManager
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar, trust_as_template
from ansible.vars.hostvars import HostVars
from ansible.vars.manager import VariableManager

from _collection_files import REPO_ROOT
from test_owned_mcp_servers import _config_context
from test_profile_contract import _defaults, _jinja_env

HUB_VARS = yaml.safe_load((REPO_ROOT / "inventory/host_vars/hermes-hub.yml").read_text())


def _pinned_toolsets() -> set[str]:
    """Return every toolset of the Hermes release that the role pins, without the bundles made of other toolsets."""
    tag = f"v{_defaults()['hermes_agent_version']}"
    url = f"https://raw.githubusercontent.com/NousResearch/hermes-agent/{tag}/tools/toolsets.py"
    # curl waits and tries again when GitHub answers 429.
    command = ["curl", "-fsS", "--retry", "5", "--retry-max-time", "120", "--max-time", "20", url]
    module = ast.parse(subprocess.run(command, check=True, capture_output=True).stdout)
    table = next(
        node.value
        for node in module.body
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "TOOLSETS"
    )
    return {
        key.value
        for key, spec in zip(table.keys, table.values, strict=True)
        if not key.value.startswith("hermes-")
        and not {"includes", "posture"} & {keyword.arg for keyword in spec.keywords}
    }


@pytest.fixture
def hub(monkeypatch):
    """Return a function that templates an expression as the hub, with one more agent in the inventory."""
    monkeypatch.setenv("PROXMOX_SUBDOMAIN", "example.test")
    loader = DataLoader()
    inventory = InventoryManager(loader=loader, sources=[str(REPO_ROOT / "inventory/hosts.yml")])
    inventory.add_group("hermes_agent_group")
    variables = VariableManager(loader=loader, inventory=inventory)
    HostVars(inventory=inventory, variable_manager=variables, loader=loader)
    for name, hostname in {"hermes-hub": "hermes-hub", "agent-guest": "agent"}.items():
        inventory.add_host(name, group="hermes_agent_group")
        variables.set_nonpersistent_facts(name, {"hostname": hostname})
    values = variables.get_vars(host=inventory.get_host("hermes-hub"))
    return lambda expression, **extra: Templar(loader=loader, variables=values | extra).template(
        trust_as_template(expression)
    )


def test_identity_and_isolation_come_from_the_published_inventory(hub):
    tasks = yaml.safe_load((REPO_ROOT / "inventory/load_tofu/add_hermes_agents.yml").read_text())
    added = next(task["ansible.builtin.add_host"] for task in tasks if "ansible.builtin.add_host" in task)
    registry = yaml.safe_load((REPO_ROOT / "inventory/load_tofu/hermes_agent_registry.yml").read_text())
    guest = {
        "item": {"key": "hermes-hub", "value": {"tags": ["hermes-agent", "hermes-isolated"]}},
        "_ai_agent_by_container": {"hermes-hub": "hermes-hub"},
        **registry,
    }
    assert hub(added["hermes_agent_identity"], **guest) == "hermes-hub"
    assert hub(added["hermes_agent_isolated"], **guest) is True
    assert not {"hermes_agent_identity", "hermes_agent_id", "hermes_agent_isolated"} & set(HUB_VARS)


def test_proxy_admits_only_the_other_agents_and_the_sign_in(hub):
    assert hub("{{ hermes_agent_research_egress_hosts }}") == ["agent.example.test", "authelia.example.test"]


def test_rendered_config_denies_every_toolset_of_the_pinned_release():
    context = _config_context("hermes-hub") | HUB_VARS | {
        "hermes_agent_is_isolated": True,
        "hermes_agent_api_server_key": "fixture-key",
        "hermes_agent_webapp_enabled": True,
        "hermes_agent_webapp_port": 8080,
        "hermes_agent_webapp_trusted_proxies": [],
        "hermes_agent_dashboard_public_url": "https://hub.example.test",
        "hermes_agent_dashboard_oidc_issuer": "https://auth.example.test",
        "hermes_agent_dashboard_oidc_client_id": "fixture-client",
        "hermes_agent_kanban_max_in_progress": 1,
        "hermes_agent_kanban_max_in_progress_per_profile": 1,
        "hermes_agent_api_max_concurrent_runs": 1,
        "hermes_agent_api_server_toolsets": _defaults()["hermes_agent_api_server_toolsets"],
        "hermes_agent_cron_toolsets": [],
        "hermes_agent_context7_mcp_enabled": False,
        "hermes_agent_docs_mcp_enabled": False,
        "hermes_agent_grep_mcp_enabled": False,
        "hermes_agent_vikunja_mcp_enabled": False,
        "hermes_agent_pepper_vault_enabled": False,
    }
    rendered = yaml.safe_load(_jinja_env().get_template("config.yaml.j2").render(**context))
    denied = set(rendered["agent"]["disabled_toolsets"])
    # An allow-list is not enough: Hermes adds a platform's native toolsets even to an empty one.
    assert _pinned_toolsets() - denied == set()
    assert all(set(toolsets) <= denied for toolsets in rendered["platform_toolsets"].values())
    assert not rendered.get("mcp_servers")
    assert not rendered.get("a2a_agents")
    assert rendered["webapp"]["enabled"] is True
