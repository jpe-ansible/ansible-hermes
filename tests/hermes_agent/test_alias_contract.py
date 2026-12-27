"""Recorder deployments keep message logging off."""

from _collection_files import role_dir
from _role_files import role_defaults


def test_recorders_disable_message_logging() -> None:
    defaults = role_defaults(role_dir("llm_router"))
    seeded = {entry["role"]: entry for entry in defaults["_llm_router_role_deployments_source"]}
    for role in ("recorder", "recorder-medium"):
        assert seeded[role]["litellm_params"]["turn_off_message_logging"] is True, role
