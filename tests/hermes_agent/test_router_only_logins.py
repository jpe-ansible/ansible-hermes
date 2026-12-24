"""The app login domains are read only by the router."""
from pathlib import Path

import yaml
from jinja2.nativetypes import NativeEnvironment


ROOT = Path(__file__).resolve().parents[2]


def test_app_logins_are_read_only_by_the_router():
    directory = ROOT / "inventory/group_vars/all/openbao_secrets"
    identities = yaml.safe_load((directory / "10-domains-identities.yml").read_text())
    roster = yaml.safe_load((directory / "11-roster-domains.yml").read_text())
    env = NativeEnvironment()
    readers = env.from_string(identities["openbao_app_agent_tier_reader_domains"]).render(
        agent_callers_app_logins=[{"tier": "example-read"}],
        openbao_agent_tier_reader_extra_tiers=["example-extra"],
    )
    groups = env.from_string(roster["openbao_secrets_domain_groups"]).render(
        _openbao_secrets_static_domains=identities["_openbao_secrets_static_domains_identities"],
        openbao_app_agent_tier_reader_domains=readers,
        ai_agents={"example": {"container": "fixture"}},
    )
    static = {d["name"] for d in identities["_openbao_secrets_static_domains_identities"]
              if d["name"].startswith("app-agent-")}
    logins = {d["name"] for d in readers} | static

    assert static
    assert {"app-agent-example-read", "app-agent-example-extra"} <= logins
    assert {name: groups.get(name) for name in logins} == {name: ["llm_router_group"] for name in logins}
    assert "hermes" not in groups
