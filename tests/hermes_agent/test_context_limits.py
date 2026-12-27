from __future__ import annotations
from typing import Any

import yaml
from ansible.plugins.filter.core import combine
from jinja2 import Environment, FileSystemLoader

from _role_files import role_defaults, resolve_isolated
from test_profile_contract import _RENDER_CONTEXT, _group_vars_all

from _collection_files import role_dir
ROLE_ROOT = role_dir("hermes_agent")


class UniqueKeyLoader(yaml.SafeLoader):
    pass


def _construct_unique_mapping(loader: UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping

UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


def _render(template: str, limits: dict[str, Any], **overrides: Any) -> tuple[str, dict[str, Any]]:
    env = Environment(
        autoescape=False,
        loader=FileSystemLoader(ROLE_ROOT / "templates"),
        trim_blocks=True,
    )
    env.filters["to_json"] = __import__("json").dumps
    env.filters["bool"] = bool
    env.filters["combine"] = combine
    env.filters["comment"] = lambda value: f"# {value}"
    defaults = role_defaults(ROLE_ROOT)
    cron_toolsets = yaml.safe_load(
        Environment()
        .from_string(str(defaults["hermes_agent_cron_toolsets"]))
        .render(hermes_agent_a2a_peers=[])
    )
    context = {**_group_vars_all(), **defaults, **_RENDER_CONTEXT}
    context.update({
        "hermes_agent_context_limits": limits,
        "hermes_agent_profile": next(
            profile for profile in defaults["hermes_agent_profiles"]
            if profile["name"] == "orchestrator"
        ),
        "hermes_agent_api_server_key": "",
        "hermes_agent_slack_bot_token": "",
        "hermes_agent_slack_app_token": "",
        "hermes_agent_a2a_peers": [],
        "hermes_agent_cron_toolsets": cron_toolsets,
        "hermes_agent_webhook_enabled": False,
        "hermes_agent_webapp_enabled": False,
        "hermes_agent_webhook_secret": "",
        "hermes_agent_github_route_private_enabled": False,
        "hermes_agent_firecrawl_enabled": False,
        "hermes_agent_dashboard_public_url": "https://dashboard.example.invalid",
        "hermes_agent_dashboard_oidc_issuer": "https://auth.example.invalid",
        "hermes_agent_dashboard_oidc_client_id": "fixture-client",
        "hermes_agent_kanban_max_in_progress": 8,
        "hermes_agent_kanban_max_in_progress_per_profile": 8,
        "hermes_agent_kanban_goal_judge_timeout_seconds": 60,
        "hermes_agent_pepper_vault_repo_url": "",
        "hermes_agent_pepper_vault_enabled": False,
    })
    context.update(overrides)
    resolve_isolated(context)
    rendered = env.get_template(template).render(**context)
    parsed = yaml.load(rendered, Loader=UniqueKeyLoader)
    return rendered, parsed
