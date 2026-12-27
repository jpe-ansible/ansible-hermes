"""Pepper's research posture and its client wiring never coexist."""

from _pepper_identity_shared import resolve


def test_research_on_turns_every_client_input_off():
    context = dict(
        hermes_agent_id='pepper', hermes_agent_isolated=True,
        hermes_agent_research_enabled=True,
        hermes_agent_bao={'YOUTRACK_MAIN_URL': 'fixture-url', 'YOUTRACK_PEPPER_RW_API_TOKEN': 'fixture-token',
                          'PEPPER_VAULT_REPO_URL': 'fixture-repository'},
        environment={'PEPPER_VAULT_ROLE_ID': 'fixture-role', 'PEPPER_VAULT_SECRET_ID': 'fixture-secret'},
        hermes_agent_pepper_vault_bao_addr='https://secrets.example.test',
    )
    assert resolve('hermes_agent_youtrack_mcp_enabled', context) == 'False'
    for name in ['youtrack_mcp_url', 'youtrack_mcp_token', 'pepper_vault_role_id', 'pepper_vault_secret_id']:
        assert resolve('hermes_agent_' + name, context) == ''
    assert resolve('hermes_agent_pepper_vault_enabled', context) == 'False'
    client = dict(context, hermes_agent_research_enabled=False)
    assert resolve('hermes_agent_youtrack_mcp_enabled', client) == 'True'
    assert resolve('hermes_agent_youtrack_mcp_token', client) == 'fixture-token'
    assert resolve('hermes_agent_pepper_vault_enabled', client) == 'True'
