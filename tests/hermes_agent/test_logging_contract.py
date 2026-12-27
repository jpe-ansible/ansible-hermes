from pathlib import Path

import pytest
import yaml
from jinja2 import Environment

from _role_files import role_defaults, role_defaults_text
from _collection_files import role_dir

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = role_defaults_text(role_dir("hermes_agent"))
RSYSLOG = (role_dir("hermes_agent") / "templates/hermes-agent-rsyslog.conf.j2").read_text()
DASHBOARD_LOGGING = (
    role_dir("hermes_agent") / "templates/hermes-dashboard-logging.conf.j2"
).read_text()
DASHBOARD_UNIT_TASKS = (
    role_dir("hermes_agent") / "tasks/gateway_and_dashboard_units.yml"
).read_text()


@pytest.mark.parametrize(("identity_tags", "roster_identity"), [
    (["hermes-agent"], None),
    (["hermes-agent", "hermes-private"], None),
    (["hermes-agent", "hermes-donna"], None),
    (["hermes-agent", "hermes-jarvis"], None),
    (["hermes-agent", "hermes-pepper"], None),
    ([], "roster-fixture"),
])
def test_rsyslog_paths_follow_inventory_identity_for_every_hermes_host(
    identity_tags: list[str], roster_identity: str | None,
) -> None:
    inventory_tasks = yaml.safe_load(
        (REPO_ROOT / "inventory/load_tofu/add_hermes_agents.yml").read_text()
    )
    add_host = next(task for task in inventory_tasks if "ansible.builtin.add_host" in task)
    identity_expression = add_host["ansible.builtin.add_host"]["hermes_agent_identity"]
    roster_map = {"fixture-hermes": roster_identity} if roster_identity else {}
    identity = Environment(autoescape=False).from_string(identity_expression).render(
        item={"key": "fixture-hermes", "value": {"tags": identity_tags}},
        _ai_agent_by_container=roster_map,
        hermes_agent_registry=yaml.safe_load(
            (REPO_ROOT / "inventory/load_tofu/hermes_agent_registry.yml").read_text()
        )["hermes_agent_registry"],
    )
    if roster_identity:
        assert identity == roster_identity

    defaults = role_defaults(role_dir("hermes_agent"))
    context = {"hermes_agent_identity": identity, "ai_agents": {identity: {}}}
    env = Environment(autoescape=False)
    for key in ("hermes_agent_id", "hermes_agent_user", "hermes_agent_home",
                "hermes_agent_hermes_home", "hermes_agent_log_directory"):
        context[key] = env.from_string(str(defaults[key])).render(**context)

    env.filters["comment"] = lambda value: f"# {value}"
    rendered = env.from_string(RSYSLOG).render(
        ansible_managed="managed by test",
        hermes_agent_syslog_host="syslog.example.invalid",
        hermes_agent_syslog_port=6514,
        hermes_agent_syslog_queue_max_disk_space="256m",
        hermes_agent_id=context["hermes_agent_id"],
        hermes_agent_hermes_home=context["hermes_agent_hermes_home"],
        hermes_agent_log_directory=context["hermes_agent_log_directory"],
        hermes_agent_profiles=[{"name": "profile-a"}, {"name": "profile-b"}],
    )
    home = context["hermes_agent_hermes_home"]
    assert home == f"/var/lib/{identity}/.hermes"
    for path in (
        f"{home}/logs/agent.log",
        f"{home}/logs/errors.log",
        f"{home}/logs/gateway.log",
        f"{home}/a2a_audit.jsonl",
        f"{home}/kanban/logs/*.log",
        f"{home}/kanban/boards/*/logs/*.log",
        f"{home}/profiles/profile-a/logs/*.log",
        f"{home}/profiles/profile-b/logs/*.log",
    ):
        assert f'File="{path}"' in rendered
    # The per-file source types are fixed for every agent; THIS agent's
    # identity rides in its own field, never another's.
    for stream in ("agent", "errors", "gateway", "a2a_audit"):
        assert f'Tag="hermes:{stream}"' in rendered
    assert f'set $!hermes_agent_identity = "{identity}";' in rendered
    assert 'Tag="hermes-profile-profile-a"' in rendered
    assert 'Tag="hermes-profile-profile-b"' in rendered
    assert "profiles/*/" not in rendered


def test_rsyslog_route_is_enabled_and_deployed_by_the_logging_tag() -> None:
    assert "hermes_agent_syslog_route_enabled: true" in DEFAULTS
    play = yaml.safe_load((REPO_ROOT / "playbooks/agents.yml").read_text())[0]
    assert play["hosts"] == "hermes_agent_group"
    runtime = next(task for task in play["tasks"][0]["block"]
                   if task.get("name") == "Include hermes_agent role")
    assert runtime["ansible.builtin.import_role"]["name"] == "jacobpevans.hermes.hermes_agent"
    assert "openbao_secrets_agent_runtime_selected" in runtime["when"]

    role_tasks = yaml.safe_load((role_dir("hermes_agent") / "tasks/main.yml").read_text())
    logging = next(task for task in role_tasks
                   if task.get("ansible.builtin.import_tasks") == "syslog_route.yml")
    assert set(logging["tags"]) == {"hermes_agent_logging", "hermes_units_gateways"}
    assert logging["when"] == "hermes_agent_syslog_route_enabled | bool"
    finalize_entry = next(task for task in role_tasks
                          if task.get("ansible.builtin.import_tasks") == "finalize.yml")
    assert finalize_entry["tags"] == "hermes_units_gateways"
    finalize = yaml.safe_load((role_dir("hermes_agent") / "tasks/finalize.yml").read_text())
    assert all(task.get("ansible.builtin.import_tasks") != "syslog_route.yml" for task in finalize)

    syslog_tasks = yaml.safe_load((role_dir("hermes_agent") / "tasks/syslog_route.yml").read_text())
    deploy = next(task for task in syslog_tasks
                  if task.get("name") == "Deploy the hermes-agent rsyslog forwarding ruleset")
    assert deploy["ansible.builtin.template"]["src"] == "hermes-agent-rsyslog.conf.j2"
    service = next(task for task in syslog_tasks if task.get("name") == "Enable and start rsyslog")
    assert service["ansible.builtin.systemd"] == {
        "name": "rsyslog", "state": "started", "enabled": True,
    }


def test_dashboard_journal_uses_the_existing_hermes_rsyslog_route() -> None:
    assert "hermes-dashboard.service.d/10-logging.conf" in DASHBOARD_UNIT_TASKS
    assert "src: hermes-dashboard-logging.conf.j2" in DASHBOARD_UNIT_TASKS
    assert "StandardOutput=journal" in DASHBOARD_LOGGING
    assert "StandardError=journal" in DASHBOARD_LOGGING
    assert "SyslogIdentifier=hermes" in DASHBOARD_LOGGING
    assert "$programname startswith 'hermes'" in RSYSLOG
