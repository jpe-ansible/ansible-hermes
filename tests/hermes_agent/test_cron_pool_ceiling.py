"""Check cron deadlines against the configured cadence and request timeout."""

from __future__ import annotations

from _cron_pool_ceiling_shared import (
    min_job_interval_seconds,
    resolved_defaults,
    router_request_timeout_seconds,
    wall_timeout_seconds,
)


def test_wall_timeout_matches_the_documented_formula() -> None:
    defaults = resolved_defaults()
    min_interval = min_job_interval_seconds(defaults)
    factor = defaults["hermes_agent_cron_pool_safety_factor"]
    router_timeout = router_request_timeout_seconds()

    expected = min(int(min_interval * factor), router_timeout - 1)

    assert wall_timeout_seconds(defaults) == expected == 1800


def test_ceiling_stays_below_every_enabled_job_schedule() -> None:
    defaults = resolved_defaults()
    ceiling = wall_timeout_seconds(defaults)
    min_interval = min_job_interval_seconds(defaults)
    assert ceiling < min_interval


def test_ceiling_stays_below_the_router_timeout() -> None:
    assert wall_timeout_seconds() < router_request_timeout_seconds()
