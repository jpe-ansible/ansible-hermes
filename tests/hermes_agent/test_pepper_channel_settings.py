"""Each shared channel has its own instructions, and only for the agent that serves it."""
from ast import literal_eval

from _pepper_identity_shared import resolve

CHANNELS = [{'id': 'C1', 'name': 'pepper-muse'}, {'id': 'C2', 'name': 'pepper-all'}]


def _value(name, identity, user_id='U1'):
    return resolve(name, dict(
        hermes_agent_id=identity, hermes_agent_identity=identity, hermes_agent_hermes_home='/data',
        hermes_agent_bao={'SLACK_MUSE_USER_ID': user_id}, hermes_agent_slack_workspace_channels=CHANNELS,
    ))


def test_pepper_gets_the_channel_its_prompt_the_guard_and_the_tag_rule():
    assert _value('hermes_agent_slack_muse_channel', 'pepper') == 'C1'
    prompt = literal_eval(_value('hermes_agent_slack_channel_prompts', 'pepper'))['pepper-muse']
    assert '<@U1>' in prompt and '/data/price-watches' in prompt
    assert '<@' not in _value('hermes_agent_pepper_muse_channel_prompt', 'pepper', user_id='')
    assert literal_eval(_value('hermes_agent_bot_loop_guard', 'pepper'))['max_hops'] == 6
    assert _value('hermes_agent_slack_allow_bots', 'pepper') == 'mentions'


def test_only_hermes_serves_slack_all_and_no_other_identity_changes():
    for identity in ('hermes', 'donna', 'jarvis'):
        assert _value('hermes_agent_slack_muse_channel', identity) == ''
        prompts = literal_eval(_value('hermes_agent_slack_channel_prompts', identity))
        assert list(prompts) == (['slack-all'] if identity == 'hermes' else [])
        assert literal_eval(_value('hermes_agent_bot_loop_guard', identity)) == {}
        assert _value('hermes_agent_slack_allow_bots', identity) == 'all'
