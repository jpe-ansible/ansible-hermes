from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_config_and_patches_tags_load_the_catalogs_they_read():
    plays = yaml.safe_load((ROOT / "playbooks/agents.yml").read_text())
    pre = [t for p in plays for t in p.get("pre_tasks", [])]
    for loader in ("tasks/load_model_catalog.yml", "tasks/load_fabric_registry.yml"):
        task = next(t for t in pre if t.get("ansible.builtin.import_tasks") == loader)
        assert {"hermes_config", "hermes_patches"} <= set(task["tags"]), loader
