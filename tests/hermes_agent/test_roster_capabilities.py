"""An agent's differences come from the role's table and the published roster."""
from pathlib import Path

import pytest
import yaml
from jinja2.nativetypes import NativeEnvironment


SETTINGS = Path(__file__).resolve().parents[2] / "inventory/group_vars/hermes_agent_group/00-agent-settings.yml"
ROLE_ENTRY = {"shared": "role", "only_role": "kept"}


@pytest.mark.parametrize("roster,expected", [
    ({}, ROLE_ENTRY),
    ({"example": {}}, ROLE_ENTRY),
    ({"example": {"capabilities": None}}, ROLE_ENTRY),
    ({"example": {"capabilities": {"shared": None, "own_skills_category": None}}}, ROLE_ENTRY),
    ({"example": {"capabilities": {"own_skills_category": "example"}}},
     {**ROLE_ENTRY, "own_skills_category": "example"}),
    ({"example": {"capabilities": {"shared": "roster"}}}, {**ROLE_ENTRY, "shared": "roster"}),
])
def test_roster_capabilities_extend_the_roles_entry(roster, expected):
    settings = yaml.safe_load(SETTINGS.read_text())
    env = NativeEnvironment()
    env.filters["combine"] = lambda a, b: {**a, **b}

    assert env.from_string(settings["hermes_agent_capabilities"]).render(
        hermes_agent_identity="example",
        hermes_agent_capabilities_by_identity={"example": ROLE_ENTRY},
        ai_agents=roster,
    ) == expected
