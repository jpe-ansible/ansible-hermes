"""Check the news prompt, triage routing and interest seed."""

from __future__ import annotations
from jinja2 import Environment
from _role_files import role_defaults

from _collection_files import role_dir
ROLE = role_dir("hermes_agent")
DEFAULTS = role_defaults(ROLE)

_ENV = Environment(autoescape=False)


def _rendered_prompt() -> str:
    """The card body as the enqueuer renders it (interest seed appended)."""
    return _ENV.from_string(DEFAULTS["hermes_agent_ai_news_cron_prompt"]).render(
        hermes_agent_wiki_path="/var/lib/hermes/wiki",
        hermes_agent_ai_news_interests=DEFAULTS["hermes_agent_ai_news_interests"],
    )


def test_volume_is_hard_capped_with_a_silent_floor() -> None:
    p = _rendered_prompt()
    assert "AT MOST 3 suggestions" in p
    assert "No news cleared the bar this run." in p


def test_actionable_items_route_to_board_triage_not_a_louder_channel() -> None:
    p = _rendered_prompt()
    assert "kanban_create" in p and "news-<slug>-<UTC-date>" in p
    assert "not another\nSlack channel" in p or "not another Slack channel" in p


# --- the interest seed -------------------------------------------------------
def test_the_seed_is_appended_to_the_card_body() -> None:
    assert "INTEREST SEED" in _rendered_prompt(), (
        "the interests var is not rendered into the prompt")


def test_the_innovation_card_reads_the_scouts_finds() -> None:
    """The operator's ask is suggestions informed by news — the innovation card
    is the proposal vehicle, so it must consult the scout's trail."""
    p = DEFAULTS["hermes_agent_daily_innovation_cron_prompt"]
    assert '"ai-news-last"' in p and "ai-news-interests.md" in p
