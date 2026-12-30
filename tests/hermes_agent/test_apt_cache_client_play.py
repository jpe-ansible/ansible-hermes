"""The shared baseline replaces the Hermes play's duplicate apt-cache setup."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ROLE = "dryvist.homelab.apt_cache_client"


def test_site_baseline_covers_hermes_before_agent_play():
    site = yaml.safe_load((ROOT / "playbooks/site.yml").read_text(encoding="utf-8"))
    baseline_index = next(
        index for index, play in enumerate(site)
        if play.get("ansible.builtin.import_playbook") == "jacobpevans.platform.baseline"
        and "hermes_agent_group" in play["vars"]["baseline_hosts"]
    )
    agents_index = next(
        index for index, play in enumerate(site)
        if play.get("ansible.builtin.import_playbook") == "agents.yml"
    )
    agents = yaml.safe_load((ROOT / "playbooks/agents.yml").read_text(encoding="utf-8"))

    assert baseline_index < agents_index
    assert all(
        task.get("ansible.builtin.import_role", {}).get("name") != ROLE
        for play in agents
        for task in play.get("pre_tasks", [])
    )
