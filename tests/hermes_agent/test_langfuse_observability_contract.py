"""Hermes Langfuse tracing is enabled only with both credentials."""

from __future__ import annotations

from pathlib import Path
from _collection_files import role_dir
REPO_ROOT = Path(__file__).resolve().parents[2]
ROLE_ROOT = role_dir("hermes_agent")
TEMPLATES = ROLE_ROOT / "templates"


def test_credentials_are_read_from_the_agent_openbao_view() -> None:
    source = (REPO_ROOT / "inventory/group_vars/hermes_agent_group/00-agent-settings.yml").read_text()
    assert "hermes_agent_bao.LANGFUSE_PUBLIC_KEY" in source
    assert "hermes_agent_bao.LANGFUSE_SECRET_KEY" in source
    assert "lookup('env', 'LANGFUSE_" not in source


def test_retired_otel_plugin_and_environment_are_absent() -> None:
    checked_roots = (
        ROLE_ROOT / "defaults",
        ROLE_ROOT / "tasks",
        TEMPLATES,
        REPO_ROOT / "inventory/group_vars/hermes_agent_group",
        REPO_ROOT / "tests/hermes_agent",
    )
    sources = "\n".join(
        path.read_text()
        for root in checked_roots
        for path in root.rglob("*")
        if path.is_file() and path.suffix in {".j2", ".yml", ".yaml", ".py"}
    )
    retired_plugin = "observability/" + "otel"
    retired_env_prefix = "HERMES_" + "OTEL_"
    assert retired_plugin not in sources
    assert retired_env_prefix not in sources
