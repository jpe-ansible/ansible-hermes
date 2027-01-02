from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml
from ansible.plugins.filter.core import combine
from jinja2 import Environment, FileSystemLoader

from _group_vars import load_group_vars_all
from _role_files import role_default_subset, role_defaults, role_tasks_text, template_text
from _cron_pool_ceiling_shared import run_budget_seconds, wall_timeout_seconds
from _collection_files import role_dir

REPO_ROOT = Path(__file__).resolve().parents[2]
ROLE_ROOT = role_dir("hermes_agent")

_RENDER_CONTEXT: dict[str, Any] = {
    "hermes_agent_plugins_enabled": ["dryvist-guardrails", "hindsight"],
    "hermes_agent_guardrails_github_readonly_profiles": ["github-maint"],
    "ansible_managed": "managed",
    "hermes_agent_model": "hermes-default",
    "hermes_agent_locked_profile_model": "local-review-fixture",
    "hermes_agent_model_provider": "custom",
    "hermes_agent_model_shared_provider_name": "hermes-shared",
    "hermes_agent_model_shared_provider": "custom:hermes-shared",
    "hermes_agent_model_base_url": "https://llm.example.com/v1",
    "hermes_agent_web_backend": "ddgs",
    "hermes_agent_web_extract_backend": "",
    "hermes_agent_model_api_mode": "chat_completions",
    "hermes_agent_model_context_length": 65536,
    "hermes_agent_model_max_tokens": 8192,
    "hermes_agent_memory_provider": "hindsight",
    "hermes_agent_log_level": "DEBUG",
    "hermes_agent_max_turns": 90,
    "hermes_agent_cron_wall_timeout_seconds": wall_timeout_seconds(),
    "hermes_agent_run_budget_seconds": run_budget_seconds(),
    "hermes_agent_context_compression_enabled": True,
    "hermes_agent_context_compression_threshold": 0.75,
    "hermes_agent_compression_model": "hermes-default",
    "hermes_agent_kanban_goal_mode": True,
    "hermes_agent_slack_scheduling_toolsets": [],
    "hermes_agent_kanban_goal_judge_model": "judge",
    "hermes_agent_kanban_goal_judge_timeout_seconds": 60,
    "hermes_agent_session_reset_at_hour": 4,
    "hermes_agent_session_reset_idle_minutes": 1440,
    "hermes_agent_session_auto_prune": True,
    "hermes_agent_session_retention_days": 90,
    "hermes_agent_mcp_tool_timeout_seconds": 180,
    "hermes_agent_docs_mcp_url": "https://mcp.example.com/docs",
    # Grep dials upstream directly, so use its public fixture URL.
    "hermes_agent_grep_mcp_url": "https://mcp.grep.app",
    "hermes_agent_vikunja_mcp_url": "https://mcp.example.com/vikunja",
    "hermes_agent_vikunja_bridge_token": "",
    "hermes_agent_vikunja_api_token": "",
    "hermes_agent_nautobot_mcp_url": "https://mcp.example.com/nautobot",
    "hermes_agent_splunk_mcp_enabled": True,
    "hermes_agent_splunk_access": True,
    "hermes_agent_splunk_mcp_url": "https://mcp.example.com/splunk",
    "hermes_agent_docs_mcp_enabled": True,
    "hermes_agent_grep_mcp_enabled": True,
    "hermes_agent_vikunja_mcp_enabled": True,
    "hermes_agent_nautobot_mcp_enabled": False,
    "hermes_agent_timezone": "UTC",
}

_RENDER_CONTEXT.update(
    role_default_subset(
        ROLE_ROOT,
        "hermes_agent_browser_auto_local_for_private_urls",
        "hermes_agent_browser_args",
        "hermes_agent_browser_inactivity_timeout",
        "hermes_agent_chromium_executable",
        "hermes_agent_reasoning_effort",
    )
)


def _jinja_env() -> Environment:
    # A loader, so `{% include %}` in an env template resolves out of the
    # role's templates/ dir the way Ansible's own template action resolves it.
    env = Environment(autoescape=False, loader=FileSystemLoader(ROLE_ROOT / "templates"))
    env.filters["to_json"] = json.dumps
    env.filters["bool"] = bool
    # Ansible's own filter: a stand-in that ignored `recursive` hid a repeated key in locked profiles.
    env.filters["combine"] = combine
    env.filters["comment"] = lambda v: f"# {v}"
    # A stable test-only key derived from the full descriptor. Runtime uses the
    # dryvist.homelab filter to select these exact OpenBao fields.
    env.filters["dryvist.homelab.secret_path"] = lambda descriptor, form="field": json.dumps(
        {"form": form, **descriptor}, sort_keys=True
    )
    # Passthrough: this module isn't testing router-key selection (that's
    # test_profile_router_key_selection.py), just credential blanking, so a
    # missing bao_apps_secrets field should render blank here, not raise.
    env.filters["mandatory"] = lambda v, msg="": v
    env.filters["regex_replace"] = lambda value, pattern, replacement: re.sub(pattern, replacement, str(value))
    env.tests["contains"] = lambda seq, item: item in seq
    return env


def _defaults() -> dict[str, Any]:
    return role_defaults(ROLE_ROOT)


def _managed_learning_render_context(memory_provider: str) -> dict[str, Any]:
    defaults = _defaults()
    return {
        "hermes_agent_skills_creation_nudge_interval": defaults[
            "hermes_agent_skills_creation_nudge_interval"
        ],
        "hermes_agent_skills_write_approval": defaults[
            "hermes_agent_skills_write_approval"
        ],
        "hermes_agent_memory_nudge_interval": int(
            _jinja_env()
            .from_string(str(defaults["hermes_agent_memory_nudge_interval"]))
            .render(hermes_agent_memory_provider=memory_provider)
        ),
        "hermes_agent_curator_enabled": defaults["hermes_agent_curator_enabled"],
    }

_RENDER_CONTEXT.update(
    _managed_learning_render_context(str(_RENDER_CONTEXT["hermes_agent_memory_provider"]))
)

_RENDER_CONTEXT["hermes_agent_vikunja_mcp_available"] = yaml.safe_load(
    _jinja_env()
    .from_string(str(_defaults()["hermes_agent_vikunja_mcp_available"]))
    .render(**_RENDER_CONTEXT)
)


def _group_vars_all() -> dict[str, Any]:
    """all.yml plus the tofu_data it derives ai_llm_concurrency from.

    ai_llm_concurrency is a Jinja expression over tofu_data.constants.serving
    (dryvist/tofu-proxmox's pipeline_constants.serving.llm_concurrency, published
    at playbook run time) rather than a bare int. tofu_data doesn't exist outside
    a real inventory load, so a fixture stands in here: 16, the max_num_seqs of
    the active vLLM profile. ai_llm_concurrency is pre-rendered against it so
    _effective's single-pass render below sees a resolved int.
    """
    group_vars = load_group_vars_all()
    group_vars["tofu_data"] = {"constants": {"serving": {"llm_concurrency": 16}}}
    group_vars["ai_llm_concurrency"] = (
        _jinja_env().from_string(str(group_vars["ai_llm_concurrency"])).render(**group_vars)
    )
    return group_vars


def _effective(key: str) -> int:
    """Resolve a defaults value that may derive from a group_vars constant.

    The caps below are Jinja expressions over ai_agent_default_concurrency
    (not ai_llm_concurrency) rather than bare ints, so comparing the raw YAML would assert the TEMPLATE TEXT and
    pass or fail for the wrong reason. Render it the way Ansible would and
    assert the value that actually reaches the config.
    """
    raw = _defaults()[key]
    if isinstance(raw, int):
        return raw
    rendered = _jinja_env().from_string(str(raw)).render(**_group_vars_all())
    return int(rendered)


def _profiles() -> list[dict[str, Any]]:
    gates = _group_vars_all()
    return [
        p for p in _defaults()["hermes_agent_profiles"]
        if not p.get("feature_gate") or gates.get(p["feature_gate"], False)
    ]


def test_kanban_caps_use_the_shared_agent_concurrency() -> None:
    assert _group_vars_all()["ai_agent_default_concurrency"] == 8
    assert _effective("hermes_agent_kanban_max_in_progress") == 8
    assert _effective("hermes_agent_kanban_max_in_progress_per_profile") == 8
    assert _effective("hermes_agent_api_max_concurrent_runs") == 8


def test_hermes_gateway_renders_agent_api_cap_as_eight() -> None:
    template = template_text(ROLE_ROOT, "config.yaml.j2")
    # The template's own live line, not a copy of it: a commented-out or
    # renamed line leaves nothing to render and fails here.
    lines = [
        candidate.strip()
        for candidate in template.splitlines()
        if candidate.strip().startswith("max_concurrent_runs:")
    ]
    assert len(lines) == 1, "config.yaml.j2 needs exactly one live max_concurrent_runs line"

    context = {**_group_vars_all(), **_defaults()}
    context["hermes_agent_api_max_concurrent_runs"] = _effective(
        "hermes_agent_api_max_concurrent_runs"
    )
    rendered = _jinja_env().from_string(lines[0]).render(**context)
    assert yaml.safe_load(rendered) == {"max_concurrent_runs": 8}


def test_profiles_tasks_are_wired_before_the_direct_cron_reconcile() -> None:
    """Reconcile profile-scoped skills before the jobs that use them."""
    tasks = role_tasks_text(ROLE_ROOT)
    profiles_idx = tasks.index("Reconcile named Hermes operating profiles")
    direct_idx = tasks.index("Reconcile the agentic direct-deliver digest crons")
    assert profiles_idx < direct_idx


def test_default_profile_has_no_static_write_github_token() -> None:
    defaults = _defaults()
    default_env = template_text(ROLE_ROOT, "hermes-env.j2")
    group_vars = "".join(
        path.read_text()
        for path in sorted((REPO_ROOT / "inventory" / "group_vars" / "hermes_agent_group").glob("*.yml"))
    )

    assert "hermes_agent_github_issues_pat" not in defaults
    assert "hermes_agent_github_issues_pat" not in group_vars
    assert not any(line.startswith("GH_PAT_WRITE_PROJECT_ISSUES=") for line in default_env.splitlines())
