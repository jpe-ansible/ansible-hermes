"""Play loaders cover every effective tag on the role's brain assertions."""

from __future__ import annotations

from pathlib import Path

import yaml

from _role_files import include_file, task_tags, walk_tagged_tasks
from _collection_files import role_dir
ROLE = role_dir("hermes_agent")
TASKS = ROLE / "tasks"
PLAYBOOK = Path(__file__).resolve().parents[2] / "playbooks" / "agents.yml"
SITE_PLAYBOOK = PLAYBOOK.with_name("site.yml")


def test_every_guest_group_gets_the_baseline_once() -> None:
    groups = [
        play["vars"]["baseline_hosts"].split(":")
        for play in yaml.safe_load(SITE_PLAYBOOK.read_text())
        if play.get("ansible.builtin.import_playbook") == "jacobpevans.platform.baseline"
    ]
    assert groups == [["squid_group"], ["hermes_agent_group", "hermes_ui_group", "hindsight_group"]]


def test_registry_loaders_carry_every_brain_assertion_tag() -> None:
    tasks = yaml.safe_load((TASKS / "main.yml").read_text())
    assertion_tags = {
        tag
        for task, tags, _, opaque in walk_tagged_tasks(tasks, TASKS)
        if not opaque and task.get("name") == "Assert Hermes Agent brain-wiring contracts hold before converging"
        for tag in tags
    }
    assert assertion_tags

    play = yaml.safe_load(PLAYBOOK.read_text())[0]
    loaders = {
        include_file(task, "ansible.builtin.import_tasks"): task
        for task in play["pre_tasks"]
        if include_file(task, "ansible.builtin.import_tasks")
        in {"tasks/load_model_catalog.yml", "tasks/load_fabric_registry.yml"}
    }
    assert set(loaders) == {
        "tasks/load_model_catalog.yml",
        "tasks/load_fabric_registry.yml",
    }
    for target, loader in loaders.items():
        missing = assertion_tags - set(task_tags(loader))
        assert not missing, f"{target} skips brain assertion tags: {sorted(missing)}"
