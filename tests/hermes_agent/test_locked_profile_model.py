"""Locked-profile models and the eval shadows that test_locked_profile_contract.py leaves out."""
from __future__ import annotations

from test_eval_profile_contract import _render_config
from test_locked_profile_contract import _clerk

SHADOW_KEYS = {
    "name", "description", "model", "mcp", "locked", "feature_gate",
    "soul_standalone_file", "memory_enabled", "a2a",
}
from test_profile_contract import _defaults, _group_vars_all


def test_eval_shadow_renders_its_declared_model_and_only_the_eval_tier() -> None:
    shadow = _shadows()[0]
    config = _render_config(shadow, "hindsight")
    assert config["model"]["default"] == "medium"
    assert set(config["mcp_servers"]) == {"youtrack_eval_write"}
    assert "plugins" not in shadow and "toolsets" not in shadow
    assert shadow["soul_standalone_file"] == _clerk()["soul_standalone_file"]
    assert _group_vars_all()[shadow["feature_gate"]] is True


def _shadows() -> list[dict]:
    return [p for p in _defaults()["hermes_agent_profiles"] if p.get("locked") and "-eval-" in p["name"]]


def test_eval_shadows_are_minimal_and_gated_on() -> None:
    assert [p["name"] for p in _shadows()] == ["youtrack-clerk-eval-medium"]
    for shadow in _shadows():
        assert set(shadow) == SHADOW_KEYS
        assert shadow["mcp"] == ["youtrack_eval_write"]
        assert shadow["memory_enabled"] is False
        assert shadow["feature_gate"] == f"llm_router_hermes_{shadow['name'].replace('-', '_')}_key_enabled"
        assert _group_vars_all()[shadow["feature_gate"]] is True
