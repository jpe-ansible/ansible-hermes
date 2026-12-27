"""Offline Pepper boundary regressions using the shipped inventory expressions."""

import pytest
import yaml
from jinja2 import Environment, StrictUndefined
from jinja2.nativetypes import NativeEnvironment

from _pepper_identity_shared import ROOT, ROLE, resolve
from _role_files import role_defaults
from test_context_limits import _render


def test_polluted_controller_cannot_supply_shared_credentials():
    context = dict(hermes_agent_identity='pepper', hermes_agent_id='pepper',
                   hermes_agent_isolated=True,
                   hermes_agent_env_prefix='PEPPER', hermes_agent_bao={},
                   bao_local_llm_secrets={'CONTEXT7_API_KEY': 'poison'},
                   environment={key: 'poison' for key in [
                       'WEBHOOK_SECRET', 'FIRECRAWL_API_KEY', 'CONTEXT7_API_KEY',
                       'ZAMMAD_API_TOKEN', 'HERMES_GITHUB_PUBLIC_VAULT_ROLE_ID',
                       'HERMES_AGENT_MODEL_API_KEY']})
    for field in ['webhook_secret', 'firecrawl_api_key', 'context7_api_key',
                  'zammad_api_token', 'zammad_url']:
        assert resolve('hermes_agent_' + field, context) == ''
    assert resolve('hermes_agent_model_api_key', dict(context, bao_apps_secrets={
        'hermes_default_llm_router_key': 'poison'})) == ''
    context['hermes_agent_bao'] = {'pepper_llm_router_key': 'own'}
    assert resolve('hermes_agent_model_api_key', context) == 'own'


def test_identity_mapping_and_conflicting_tag_rejection():
    tasks = yaml.safe_load((ROOT / 'inventory/load_tofu/add_hermes_agents.yml').read_text())
    mapping = next(t['ansible.builtin.add_host']['hermes_agent_identity'] for t in tasks
                   if 'ansible.builtin.add_host' in t)
    guards = next(t['ansible.builtin.assert']['that'] for t in yaml.safe_load(
        (ROOT / 'inventory/load_tofu/assert_hermes_identity.yml').read_text())
                  if t['name'] == 'Reject conflicting or unrecognized Hermes identity markers')
    env = Environment(undefined=StrictUndefined)
    env.filters.update(difference=lambda a, b: list(set(a) - set(b)),
                       intersect=lambda a, b: list(set(a) & set(b)))
    tags = ['hermes-agent', 'hermes-pepper']
    context = dict(item={'key': 'fixture', 'value': {'tags': tags}},
                   _ai_agent_by_container={},
                   hermes_agent_registry=yaml.safe_load(
                       (ROOT / 'inventory/load_tofu/hermes_agent_registry.yml').read_text()
                   )['hermes_agent_registry'])
    assert env.from_string(mapping).render(context) == 'pepper'
    for markers, valid in [(tags, True), (tags + ['hermes-donna'], False),
                           (tags + ['hermes-jarvis'], False),
                           (['hermes-pepper'], False), (['hermes-agent', 'hermes-unknown'], False)]:
        context['identity_markers'] = markers
        assert all(env.from_string('{{ ' + expr + ' }}').render(context) == 'True'
                   for expr in guards) == valid


def test_pepper_receives_no_github_approle_inputs_from_polluted_environment():
    group = yaml.safe_load((ROOT / 'inventory/group_vars/hermes_agent_group/90-github-identity.yml').read_text())
    env = Environment(undefined=StrictUndefined)
    env.globals['lookup'] = lambda *args: 'poison'
    env.filters['bool'] = bool
    context = dict(hermes_agent_identity='pepper', hermes_agent_isolated=True,
                   hermes_agent_github_vault_env_prefix='HERMES_')
    for capability in ['hermes_agent_github_private_boundary', 'hermes_agent_github_reviewer']:
        context[capability] = NativeEnvironment().from_string(group[capability]).render(context)
    for boundary in group['hermes_agent_github_identity_approles'].values():
        for expression in boundary.values():
            assert env.from_string(expression).render(context) == ''
    assert env.from_string(group['hermes_agent_github_identity_sets']).render(context) == '{}'


@pytest.mark.parametrize(('identity', 'isolated'), [
    ('pepper', True), ('hermes', False), ('hermes-private', False), ('donna', False), ('jarvis', False),
])
def test_rendered_pepper_capabilities_and_existing_identity_behavior(identity, isolated):
    defaults = role_defaults(ROLE)
    context = dict(hermes_agent_id=identity, hermes_agent_isolated=isolated,
                   hindsight_service_enabled=True)
    provider = resolve('hermes_agent_memory_provider', context)
    goal_mode = resolve('hermes_agent_kanban_goal_mode', context) == 'True'
    plugins = yaml.safe_load(resolve('hermes_agent_plugins', dict(
        context, hermes_agent_plugins_core=defaults['hermes_agent_plugins_core'],
        hermes_agent_langfuse_enabled=False)))
    _, config = _render(
        'config.yaml.j2', {}, hermes_agent_id=identity, hermes_agent_isolated=isolated,
        hermes_agent_memory_provider=provider, hermes_agent_kanban_goal_mode=goal_mode,
        hermes_agent_api_server_key='fixture', hermes_agent_slack_bot_token='fixture',
        hermes_agent_api_max_concurrent_runs=1,
        hermes_agent_api_server_toolsets=defaults['hermes_agent_api_server_toolsets'],
        hermes_agent_cron_toolsets=defaults['hermes_agent_api_server_toolsets'],
        hermes_agent_slack_toolsets=defaults['hermes_agent_api_server_toolsets'] + ['clarify', 'messaging'],
        hermes_agent_kanban_orchestrator_profile=defaults['hermes_agent_kanban_orchestrator_profile'],
        hermes_agent_plugins_enabled=[p['name'] for p in plugins],
        hermes_agent_kanban_goal_judge_model='fixture-judge',
    )
    if isolated:
        assert provider == ''
        assert config['memory'] == {
            'nudge_interval': 0, 'memory_enabled': False, 'user_profile_enabled': False}
        assert 'hindsight' in config['plugins']['enabled']
        assert config['platform_toolsets'] == {
            **{platform: ['kanban'] for platform in ['cli', 'cron', 'api_server']},
            'slack': ['kanban', 'messaging']}
        assert set(['terminal', 'code_execution', 'web', 'search', 'browser', 'file',
                    'memory', 'skills', 'delegation']).issubset(config['agent']['disabled_toolsets'])
        assert config['kanban']['default_assignee'] == 'default'
        assert config['kanban']['orchestrator_profile'] == 'default'
        assert config['kanban']['dispatch_profiles'] == ['default']
        assert {'project', 'desktop_ui', 'catalog'} <= set(config['agent']['disabled_toolsets'])
        assert goal_mode is False
        assert 'goal_judge' not in config['auxiliary']
    else:
        assert provider == 'hindsight'
        assert config['memory']['provider'] == 'hindsight'
        assert config['memory']['memory_enabled'] is False
        assert config['memory']['user_profile_enabled'] is False
        extra = ['curtain-tools'] if identity == 'jarvis' else []
        assert config['plugins']['enabled'] == [p['name'] for p in defaults['hermes_agent_plugins_core']] + extra
        assert config['agent']['disabled_toolsets'] == defaults['hermes_agent_disabled_toolsets']
        assert config['platform_toolsets'] == {
            'cron': defaults['hermes_agent_api_server_toolsets'],
            'api_server': defaults['hermes_agent_api_server_toolsets'],
            'slack': defaults['hermes_agent_api_server_toolsets'] + ['clarify', 'messaging']}
        assert config['kanban']['default_assignee'] == 'orchestrator'
        assert config['kanban']['orchestrator_profile'] == 'orchestrator'
        assert 'dispatch_profiles' not in config['kanban']
        assert goal_mode is True
        assert config['auxiliary']['goal_judge']['model'] == 'fixture-judge'
