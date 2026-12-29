"""The container lookup of the inventory loader comes from the published roster."""

from pathlib import Path

import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar, trust_as_template

ROOT = Path(__file__).resolve().parents[2]


def test_agent_without_container_is_skipped() -> None:
    (task,) = yaml.safe_load((ROOT / "inventory/load_tofu/derive_agent_map.yml").read_text(encoding="utf-8"))
    templar = Templar(loader=DataLoader())
    templar.available_variables = {
        "_ai_agents": {
            "first": {"container": "guest-one"},
            "third": {"description": "runs without a guest"},
            "second": {"container": "guest-two"},
        }
    }

    rendered = templar.template(trust_as_template(task["ansible.builtin.set_fact"]["_ai_agent_by_container"]))

    assert rendered == {"guest-one": "first", "guest-two": "second"}
