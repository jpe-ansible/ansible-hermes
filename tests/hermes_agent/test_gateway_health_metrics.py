"""The gateway uses the shared telemetry endpoint."""

from __future__ import annotations

from _collection_files import role_dir
from _role_files import role_defaults


def test_native_endpoint_default_is_the_orchestration_endpoint() -> None:
    # Read raw: a literal here would bypass the shared OTLP endpoint every consumer reads.
    assert role_defaults(role_dir("hermes_agent"))["hermes_agent_otel_endpoint"] == "{{ ai_orchestration_otel_endpoint }}"
