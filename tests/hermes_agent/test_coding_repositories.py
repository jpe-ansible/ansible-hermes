"""The repositories the split and intake jobs may name."""
from pathlib import Path

import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.plugins.loader import init_plugin_loader, lookup_loader
from ansible.template import Templar, trust_as_template

VALUES = Path(__file__).resolve().parents[2] / "inventory/group_vars/hermes_agent_group/00-agent-settings.yml"
AREAS_URL = ("https://raw.githubusercontent.com/jpe-ansible/ansible-automation/v0"
             "/inventory/group_vars/docker_ai_group.yml")
AREAS = "hatchet_docker_work_loop_areas: {a: {repositories: [o/one, o/two]}, b: {repositories: [o/two]}}"


def read_areas(_lookup, terms, _variables=None, **options):
    assert (terms, options["split_lines"]) == ([AREAS_URL], False)
    return [AREAS]


def test_coding_repositories_join_every_source_once(monkeypatch):
    init_plugin_loader()
    url_lookup = type(lookup_loader.get("ansible.builtin.url"))
    monkeypatch.setattr(url_lookup, "run", read_areas)
    monkeypatch.setenv("OPENHANDS_VIKUNJA_TASK_REPO_ALLOWLIST", "o/one, o/three")
    value = yaml.safe_load(VALUES.read_text(encoding="utf-8"))["hermes_agent_coding_repositories"]

    rendered = Templar(loader=DataLoader()).template(trust_as_template(value))

    assert rendered == "o/one, o/two, jpe-ai-agents/ai-llm-prompts, jpe-ansible/ansible-productivity, o/three"
