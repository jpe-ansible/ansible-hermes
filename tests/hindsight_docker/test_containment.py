"""The managed stop gate must not start Hindsight or destroy its data."""

from pathlib import Path

import jinja2
import pytest
import yaml

from _compose_render import INVENTORY_DEFAULTS, ROLE_DEFAULTS, render
from _collection_files import role_dir

ROOT = Path(__file__).resolve().parents[2]
ROLE = role_dir("hindsight_docker")


def _tasks(name):
    return yaml.safe_load((ROLE / "tasks" / name).read_text())


def _condition(expression, **values):
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.filters["bool"] = lambda value: (
        value if isinstance(value, bool) else str(value).lower() in {"1", "true", "yes", "on"}
    )
    return bool(env.compile_expression(expression)(**values))


def test_normal_containment_neither_renders_nor_requires_secrets():
    main = _tasks("main.yml")
    contain = next(task for task in main if task.get("ansible.builtin.import_tasks") == "contain.yml")
    deploy = next(task for task in main if task.get("ansible.builtin.import_tasks") == "deploy.yml")
    assert yaml.safe_load(jinja2.Environment().from_string(
        INVENTORY_DEFAULTS["hindsight_service_enabled"]
    ).render()) is False
    assert ROLE_DEFAULTS["hindsight_docker_migration_approved_image"] == ""
    for enabled, approved, contains, deploys in (
        (False, False, True, False),
        (False, True, True, True),
        (True, False, False, True),
        (True, True, False, True),
    ):
        values = dict(hindsight_service_enabled=enabled, hindsight_docker_migration_approved_image="target" if approved else "")
        assert _condition(contain["when"], **values) is contains
        assert _condition(deploy["when"], **values) is deploys
    assert _condition(contain["when"]) is True
    assert _condition(deploy["when"], hindsight_docker_migration_approved_image="") is False
    deploy_tasks = _tasks("deploy.yml")
    assert any("ansible.builtin.template" in task for task in deploy_tasks)
    assert any("ansible.builtin.assert" in task for task in deploy_tasks)


@pytest.mark.parametrize("state,enabled", [(True, True), (False, False), ("false", False), ("true", False), (None, False)])
def test_published_service_state_requires_a_real_boolean(state, enabled):
    template = jinja2.Environment().from_string(INVENTORY_DEFAULTS["hindsight_service_enabled"])
    rendered = template.render(tofu_data={"constants": {"service_state": {"hindsight_enabled": state}}})
    assert yaml.safe_load(rendered) is enabled


def test_inventory_enables_native_consolidation_with_bounded_reconciliation():
    inputs = yaml.safe_load((ROOT / "inventory/group_vars/hindsight_group.yml").read_text())
    env = yaml.safe_load(render(inputs, strict=True))["services"]["hindsight"]["environment"]
    assert env["HINDSIGHT_API_ENABLE_AUTO_CONSOLIDATION"] == "true"
    assert env["HINDSIGHT_API_CONSOLIDATION_RECONCILE_INTERVAL_SECONDS"] == "21600"
    assert env["HINDSIGHT_API_WORKER_CONSOLIDATION_RESERVED_SLOTS"] == "0"
    assert env["HINDSIGHT_API_WORKER_MAX_SLOTS"] == "1"
    assert env["HINDSIGHT_API_CONSOLIDATION_LLM_PARALLELISM"] == "1"
    assert env["HINDSIGHT_API_MENTAL_MODEL_REFRESH_TICK_SECONDS"] == "0"


def test_all_replicas_and_dr_jobs_stop_before_serial_migration():
    plays = yaml.safe_load((ROOT / "playbooks/hindsight.yml").read_text())
    stopped = next(index for index, play in enumerate(plays) if play["name"].startswith("Stop every Hindsight"))
    service = next(index for index, play in enumerate(plays) if play["name"] == "Configure Hindsight agent-memory service")
    preplay = plays[stopped]
    assert stopped < service
    assert preplay["hosts"] == "hindsight_group"
    assert "serial" not in preplay
    assert preplay["any_errors_fatal"] is True
    assert not preplay.get("ignore_unreachable", False)
    preflight = next(task for task in preplay["tasks"] if task.get("ansible.builtin.include_role", {}).get("tasks_from") == "maintenance_preflight.yml")
    stop_blocks = [task for task in preplay["tasks"] if "block" in task]
    assert [task["block"][0]["ansible.builtin.include_role"]["tasks_from"] for task in stop_blocks] == ["stop.yml", "contain.yml"]
    for task in [preflight, *stop_blocks]:
        for enabled, approved in ((False, False), (False, True), (True, True), (True, False)):
            assert _condition(
                task["when"],
                hindsight_service_enabled=enabled,
                hindsight_docker_migration_approved_image="target" if approved else "",
            ) is approved
