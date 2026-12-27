"""Offline Pepper Grafana Cloud boundary regressions."""
from jinja2.nativetypes import NativeEnvironment

import yaml

from _pepper_identity_shared import ROOT, _secret_path_filter, resolve


def test_grafana_cloud_leaf_and_fields_are_scoped_to_pepper():
    roster_path = ROOT / 'inventory/group_vars/all/openbao_secrets/11-roster-domains.yml'
    roster = yaml.safe_load(roster_path.read_text())
    paths = NativeEnvironment().from_string(
        roster['openbao_secrets_agent_extra_paths']['pepper']
    ).render(
        openbao_secrets_youtrack_url_path=roster['openbao_secrets_youtrack_url_path'],
        openbao_secrets_kv_mount='secret',
    )
    grafana_entry = next(
        path for path in paths
        if isinstance(path, dict) and path.get('service') == 'grafana-cloud'
    )
    assert _secret_path_filter()(grafana_entry).split('/') == [
        'ext-saas', 'grafana-cloud', 'main', 'rw'
    ]

    non_admin_path = _secret_path_filter()(
        {'service': 'firecrawl', 'instance': 'pepper', 'access': 'ro'},
        services=[{'zone': 'int', 'service': 'firecrawl', 'instances': ['pepper']}],
    )
    assert non_admin_path.split('/') == ['int', 'firecrawl', 'pepper', 'ro']

    own_url = 'https://grafana.example.test'
    own_token = 'pepper-fixture-token'
    own_fields = {'GRAFANA_CLOUD_URL': own_url, 'GRAFANA_CLOUD_TOKEN': own_token}
    pepper_context = {
        'hermes_agent_identity': 'pepper',
        'hermes_agent_id': 'pepper',
        'hermes_agent_bao': own_fields,
    }
    assert resolve('hermes_agent_grafana_cloud_url', pepper_context) == own_url
    assert resolve('hermes_agent_grafana_cloud_token', pepper_context) == own_token
    assert resolve('hermes_agent_grafana_cloud_url', {
        'hermes_agent_identity': 'hermes',
        'hermes_agent_id': 'hermes',
        'hermes_agent_bao': own_fields,
    }) == ''
    assert resolve('hermes_agent_grafana_cloud_token', {
        'hermes_agent_identity': 'hermes',
        'hermes_agent_id': 'hermes',
        'hermes_agent_bao': own_fields,
    }) == ''
