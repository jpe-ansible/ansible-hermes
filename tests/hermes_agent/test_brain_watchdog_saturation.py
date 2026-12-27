"""Safety contract for the Hermes brain watchdog: probe deadline, saturation
classification, and fleet reconcile.

Split from test_brain_watchdog_contract.py to stay under the token budget —
see _brain_watchdog_shared.py for the loaded template/defaults fixtures and
test_brain_watchdog_debounce.py for the debounce/flap-coalescing/probe-
readback contracts this leaves behind.

These are static assertions against the template text, matching the style used
by test_alert_routing.py and test_goal_mode_contract.py. They pin the
PROPERTIES that make enabling safe, not the exact numbers — the numbers are
role variables and an operator may tune them.
"""

from _brain_watchdog_shared import ALL_VARS, DEFAULTS, REPO_ROOT, ROUTER_DEFAULTS, WATCHDOG, _int_var


def test_probe_deadline_exceeds_the_router_rate_limit_backoff() -> None:
    """A probe deadline below the router's 429 backoff can never see a retry.

    The single-slot serving backend returns in well under a second when the
    slot is free; when it is busy the router takes a 429 and sleeps
    ai_router_retry_after_seconds before retrying. There is no outcome in
    between, so a deadline under that sleep measures "is the slot free right
    now" rather than "can the brain serve".

    Saturation no longer produces a DOWN edge regardless (probe_state classifies
    429 and curl rc 28 as busy), but the deadline still has to outlive one
    backoff or the probe can never observe a successful retry at all.
    """
    retry_after = int(ALL_VARS["ai_router_retry_after_seconds"])
    probe_timeout = _int_var(
        r"^hermes_agent_brain_watchdog_probe_timeout:\s*(\d+)",
        DEFAULTS,
        "hermes_agent_brain_watchdog_probe_timeout",
    )
    interval = _int_var(
        r'^hermes_agent_brain_watchdog_interval:\s*"(\d+)s"',
        DEFAULTS,
        "hermes_agent_brain_watchdog_interval",
    )
    # The router must consume the shared constant, not re-declare a literal —
    # otherwise this assertion guards a value the router no longer uses.
    assert "llm_router_retry_after_seconds: \"{{ ai_router_retry_after_seconds }}\"" in (
        ROUTER_DEFAULTS
    ), "llm_router_retry_after_seconds must derive from the group_vars/all/ constant this test reads"
    assert probe_timeout > retry_after, (
        f"probe timeout {probe_timeout}s must exceed the router's {retry_after}s retry_after"
    )
    assert probe_timeout < interval, (
        f"probe timeout {probe_timeout}s must stay under the {interval}s interval so probes "
        "cannot overlap"
    )


def test_queue_recovery_expects_the_timer_active_after_normal_operation() -> None:
    """The watchdog being enabled by default means every playbook that stops it
    for queue recovery must bring it back when that window ends — otherwise
    the first maintenance operation silently
    re-disables auto-pause/resume for good, with no alert that it happened.
    """
    recover = (REPO_ROOT / "playbooks" / "recover-hermes-queue.yml").read_text()

    assert "ActiveState == 'active'" in recover
    assert "ActiveState == 'inactive'" not in recover


def test_sustained_saturation_still_escalates_to_down() -> None:
    """Busy must not become a permanent mute.

    A watchdog that can never report a saturated brain is worse than a noisy
    one: it converts a fix for false positives into a suppressed true positive.
    If nothing can serve a single 1-token probe for busy_grace_probes cycles,
    real jobs are failing too — the router itself gives up after
    rate_limit_retries x retry_after.
    """
    assert 'result="down"' in WATCHDOG, "sustained busy must escalate into the normal DOWN path"
    assert "BUSY_GRACE_PROBES > 0 && busy + 1 >= BUSY_GRACE_PROBES" in WATCHDOG

    grace = _int_var(
        r"^hermes_agent_brain_watchdog_busy_grace_probes:\s*(\d+)",
        DEFAULTS,
        "hermes_agent_brain_watchdog_busy_grace_probes",
    )
    interval = _int_var(
        r'^hermes_agent_brain_watchdog_interval:\s*"(\d+)s"',
        DEFAULTS,
        "hermes_agent_brain_watchdog_interval",
    )
    retry_after = int(ALL_VARS["ai_router_retry_after_seconds"])
    rate_limit_retries = _int_var(
        r"^llm_router_rate_limit_retries:\s*(\d+)",
        ROUTER_DEFAULTS,
        "llm_router_rate_limit_retries",
    )

    # The brain alias is a name the Hermes agents call, so it waits out a 429
    # for its own retries, each sleeping at most LiteLLM's longest honoured
    # Retry-After (plus a second of jitter).
    hermes_retries = _int_var(
        r"^llm_router_hermes_rate_limit_retries:\s*(\d+)",
        ROUTER_DEFAULTS,
        "llm_router_hermes_rate_limit_retries",
    )
    header_ceiling = _int_var(
        r"^llm_router_retry_after_header_ceiling_seconds:\s*(\d+)",
        ROUTER_DEFAULTS,
        "llm_router_retry_after_header_ceiling_seconds",
    )

    assert grace > 0, "a zero grace disables saturation reporting entirely"
    # Must outlast the router's own tolerance, or the watchdog pages for a
    # backlog the request path would still have ridden out.
    router_tolerance = max(retry_after * rate_limit_retries, hermes_retries * (header_ceiling + 1))
    assert grace * interval > router_tolerance, (
        f"busy grace {grace * interval}s must exceed the router's own {router_tolerance}s "
        "429 tolerance, else the watchdog pages for saturation real jobs survive"
    )


def test_probe_asks_for_the_cheapest_reply_that_still_proves_generation() -> None:
    """The probe competes for the same single slot as real work, so it asks for
    the smallest reply that still proves the engine generated: max_tokens 1
    finishes on "length" (covered by the accepted finish_reason set) and still
    yields completion_tokens >= 1, which catches a wedged engine reporting zero.
    """
    assert '\\"max_tokens\\":1' in WATCHDOG
