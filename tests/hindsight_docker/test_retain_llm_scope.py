"""Hindsight retain uses its dedicated primary-route alias, with request
limits and retries justified by live observations.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from _group_vars import load_group_vars_all
from _compose_render import env_line, render
from _collection_files import role_dir
REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_FIXTURE = REPO_ROOT / "tests/hindsight_docker/fixtures/live-retain-observations.json"


def test_retain_scope_uses_the_dedicated_primary_route_alias() -> None:
    rendered = render()
    inventory = load_group_vars_all()
    selected_model = inventory["hindsight_retain_model"]
    assert f'"{selected_model}"' in env_line(rendered, "HINDSIGHT_API_RETAIN_LLM_MODEL")
    assert f'"{selected_model}"' in env_line(rendered, "HINDSIGHT_API_LLM_MODEL")


def test_retain_limits_cover_real_target_observations() -> None:
    observed = json.loads(LIVE_FIXTURE.read_text())
    replicas = observed["replicas"]
    rendered = render()

    output_cap = int(
        env_line(rendered, "HINDSIGHT_API_RETAIN_MAX_COMPLETION_TOKENS").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    request_timeout = int(
        env_line(rendered, "HINDSIGHT_API_RETAIN_LLM_TIMEOUT").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    provider_retries = int(
        env_line(rendered, "HINDSIGHT_API_RETAIN_LLM_MAX_RETRIES").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    initial_backoff = float(
        env_line(rendered, "HINDSIGHT_API_RETAIN_LLM_INITIAL_BACKOFF").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    max_backoff = float(
        env_line(rendered, "HINDSIGHT_API_RETAIN_LLM_MAX_BACKOFF").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    wall_timeout = int(
        env_line(rendered, "HINDSIGHT_API_RETAIN_WALL_TIMEOUT").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    worker_retries = int(
        env_line(rendered, "HINDSIGHT_API_WORKER_MAX_RETRIES").split(":", 1)[1]
        .strip()
        .strip('"')
    )
    worker_backoff = int(
        env_line(rendered, "HINDSIGHT_API_WORKER_TASK_RETRY_BACKOFF_SECONDS").split(":", 1)[1]
        .strip()
        .strip('"')
    )

    assert output_cap >= max(replica["output_tokens_p99"] for replica in replicas)
    assert request_timeout > max(replica["llm_latency_p99_seconds"] for replica in replicas)
    provider_retry_budget = sum(
        min(initial_backoff * (2**attempt), max_backoff) * 1.2
        for attempt in range(provider_retries)
    )
    task_attempt_budget = (provider_retries + 1) * request_timeout + provider_retry_budget
    assert worker_retries > 0 and worker_backoff > 0
    assert wall_timeout >= task_attempt_budget

    key_file = role_dir("llm_router") / "defaults/main/56-static-virtual-keys.yml"
    keys = yaml.safe_load(key_file.read_text())["_llm_router_static_virtual_keys_core"]
    hindsight_key = next(key for key in keys if key["alias"] == "hindsight")
    observed_peak = sum(replica["peak_model_calls_per_minute"] for replica in replicas)
    defaults = yaml.safe_load((role_dir("hindsight_docker") / "defaults/main.yml").read_text())
    per_replica_parallelism = int(defaults["hindsight_docker_retain_llm_max_concurrent"])
    assert all(int(replica["retain_max_concurrent"]) == per_replica_parallelism for replica in replicas)
    assert hindsight_key["rpm_limit"] == per_replica_parallelism * len(replicas) * 60
    assert hindsight_key["rpm_limit"] >= observed_peak * 5
