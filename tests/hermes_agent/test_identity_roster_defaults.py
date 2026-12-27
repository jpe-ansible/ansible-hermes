"""Roster identities project their identity and Slack channels into role defaults."""

from __future__ import annotations

from pathlib import Path
import yaml

from _role_files import resolve_isolated


def test_isolated_posture_defaults_false_and_accepts_an_explicit_override() -> None:
    group_vars = yaml.safe_load(
        (Path(__file__).resolve().parents[2] / "inventory/group_vars/hermes_agent_group/00-agent-settings.yml").read_text()
    )
    assert group_vars["hermes_agent_isolated"] is False
    assert resolve_isolated({"hermes_agent_id": "pepper"})["hermes_agent_is_isolated"] is False
    assert resolve_isolated(
        {"hermes_agent_id": "pepper", "hermes_agent_isolated": True}
    )["hermes_agent_is_isolated"] is True
