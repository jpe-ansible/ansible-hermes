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
    plays = yaml.safe_load(SITE_PLAYBOOK.read_text())
    secrets = next(
        play for play in plays if play.get("name") == "Pre-fetch resource-domain secrets from OpenBao"
    )
    guard = "ansible_run_tags | difference(['baseline']) | length > 0"
    assert secrets["tasks"][0]["when"] == guard
    assert guard in secrets["tasks"][1]["when"]
    assert secrets["tasks"][2]["when"] == guard
    # The Hermes role's `always` tasks read the model registry, which this run does not load.
    block = yaml.safe_load(PLAYBOOK.read_text())[0]["tasks"][0]["block"]
    role = next(task for task in block if task.get("name") == "Include hermes_agent role")
    assert role["when"].startswith(f"{guard} and (")
    imports = [play.get("ansible.builtin.import_playbook") for play in plays]
    baselines = [i for i, name in enumerate(imports) if name == "jacobpevans.platform.baseline"]
    groups = [plays[i]["vars"]["baseline_hosts"].split(":") for i in baselines]
    assert groups == [["squid_group"], ["hermes_agent_group", "hermes_ui_group", "hindsight_group"]]
    # The agents reach the baseline's addresses only after their egress is prepared.
    assert imports[baselines[1] - 1:baselines[1] + 2:2] == ["agent-egress.yml", "agents.yml"]
    assert "tags" not in plays[baselines[1]]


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
