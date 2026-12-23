"""Each agent gets only the GitHub token sets that its boundary allows."""
from pathlib import Path

import yaml
from jinja2.nativetypes import NativeEnvironment

VALUES = Path(__file__).resolve().parents[2] / "inventory/group_vars/hermes_agent_group/90-github-identity.yml"


def test_token_sets_follow_the_agent_boundary():
    group_vars = yaml.safe_load(VALUES.read_text())
    sets_env = NativeEnvironment()
    sets_env.filters["bool"] = bool
    sets = sets_env.from_string(group_vars["hermes_agent_github_identity_sets"])
    capabilities = {name: sets_env.from_string(group_vars[name])
                    for name in ("hermes_agent_github_private_boundary", "hermes_agent_github_reviewer")}

    def render(**context):
        return sets.render(**{name: value.render(**context) for name, value in capabilities.items()}, **context)

    assert render(hermes_agent_identity="hermes", hermes_agent_isolated=False) == {
        "review": {"public": "hermes-review-public"}}
    assert render(hermes_agent_identity="iso-agent", hermes_agent_isolated=True) == {}
    assert render(hermes_agent_identity="hermes-private", hermes_agent_isolated=False) == {
        "review": {"public": "hermes-read-public", "private": "hermes-review-private"}}
