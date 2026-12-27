"""The research posture's proxy hostnames and its inventory switch."""
import re
from pathlib import Path

import yaml
from jinja2.nativetypes import NativeEnvironment

ROOT = Path(__file__).resolve().parents[2]


def test_proxy_play_reads_no_client_endpoint_in_the_research_posture():
    client, skip = yaml.safe_load((ROOT / 'playbooks/tasks/isolated_egress_endpoints.yml').read_text())
    assert client['when'] == '_isolated_egress_clients | length > 0'
    assert skip['when'] == '_isolated_egress_clients | length == 0'
    assert skip['ansible.builtin.set_fact'] == {'squid_isolated_endpoint_hosts_by_identity': {}}
    assert 'hermes_agent_research_enabled' in client['vars']['_isolated_egress_clients']
    assert client['vars'] == skip['vars']


def test_inventory_selects_research_unless_tagged_youtrack_client():
    inventory = yaml.safe_load(
        (ROOT / 'inventory/group_vars/hermes_agent_group/95-isolated.yml').read_text())
    research = NativeEnvironment().from_string(inventory['hermes_agent_research_enabled'])
    assert research.render() is True
    assert research.render(host_tags=['hermes-agent', 'hermes-isolated']) is True
    assert research.render(host_tags=['hermes-agent', 'hermes-isolated', 'youtrack-client']) is False
    hosts = inventory['hermes_agent_research_egress_hosts']
    assert hosts
    assert {'duckduckgo.com', 'html.duckduckgo.com', 'lite.duckduckgo.com', 'search.yahoo.com',
            'www.mojeek.com', 'www.startpage.com', 'search.brave.com', 'en.wikipedia.org',
            'grokipedia.com'} <= set(hosts)
    for host in hosts:
        assert re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+', host)


def test_only_pepper_searches_through_the_router():
    inventory = yaml.safe_load(
        (ROOT / 'inventory/group_vars/hermes_agent_group/95-isolated.yml').read_text())
    via_router = NativeEnvironment().from_string(inventory['hermes_agent_web_search_via_router'])
    assert via_router.render(hermes_agent_identity='pepper') is True
    assert via_router.render(hermes_agent_identity='donna') is False
    assert via_router.render() is False
