"""Exercise the installed worker filter and migration play ordering."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml
from _collection_files import role_dir
REPO_ROOT = Path(__file__).resolve().parents[2]
ROLE_ROOT = role_dir("hindsight_docker")
SITE_YML = REPO_ROOT / "playbooks/site.yml"
HINDSIGHT_PLAYBOOK = REPO_ROOT / "playbooks/hindsight.yml"

sys.path.insert(0, str(ROLE_ROOT.parents[1] / "plugins/filter"))
from hindsight_stale_workers import hindsight_stale_worker_ids  # noqa: E402


def test_stale_worker_filter_keeps_present_and_live_absent_decommissions_only_dead_absent() -> None:
    # B1/S6: the actual decommission logic, evaluated against sample
    # worker-status text and a sample inventory group — not just structure.
    sample = (
        "Processing tasks across 3 worker(s):\n\n"
        "Worker: present-and-stale (1 task(s))\n"
        "  aaaaaaaa  reflect              bank=demo  running=5:00:00  last_update=5:00:00 ago\n\n"
        "Worker: absent-but-fresh (1 task(s))\n"
        "  bbbbbbbb  retain               bank=demo  running=0:05:00  last_update=0:05:00 ago\n\n"
        "Worker: absent-and-dead (1 task(s))\n"
        "  cccccccc  consolidation        bank=demo  running=2:10:00  last_update=2:10:00 ago\n\n"
    )
    inventory_group = ["present-and-stale"]
    threshold_seconds = 4800  # 80 minutes

    stale = hindsight_stale_worker_ids(sample, inventory_group, threshold_seconds)

    assert stale == ["absent-and-dead"]  # only the absent AND dead id


def test_stale_worker_filter_parses_multi_day_last_update_ages() -> None:
    # S-new-1: str(timedelta) embeds its own ", " at >=1 day ("1 day, ..."
    # singular, "N days, ..." plural), so a \S+ token regex silently misses
    # every task 24h or older, reading it as fresh (age 0) instead of dead.
    # Covers under-1-day, both day forms, and microseconds-present.
    sample = (
        "Processing tasks across 3 worker(s):\n\n"
        "Worker: dead-under-a-day (1 task(s))\n"
        "  aaaaaaaa  retain               bank=demo  running=5:00:00  last_update=5:00:00 ago\n\n"
        "Worker: dead-one-day-singular (1 task(s))\n"
        "  bbbbbbbb  retain               bank=demo  running=1 day, 0:00:00"
        "  last_update=1 day, 0:00:00 ago\n\n"
        "Worker: dead-multi-day-with-micros (1 task(s))\n"
        "  cccccccc  retain               bank=demo  running=3 days, 1:02:03.456789"
        "  last_update=3 days, 1:02:03.456789 ago\n\n"
    )
    stale = hindsight_stale_worker_ids(sample, [], dead_threshold_seconds=4800)
    assert set(stale) == {"dead-under-a-day", "dead-one-day-singular", "dead-multi-day-with-micros"}


def test_site_yml_imports_the_hindsight_play() -> None:
    # The play itself was split into playbooks/hindsight.yml to keep site.yml
    # under its token budget (.token-limits.yaml) — same pattern already
    # used there for agents.yml, llm-serving.yml, and phoenix.yml. The
    # imported file also holds the hindsight_bank_dr logical-DR play
    # (a separate lane), hence the combined play name here.
    site = yaml.safe_load(SITE_YML.read_text())
    hindsight_entry = next(
        p for p in site if p.get("ansible.builtin.import_playbook") == "hindsight.yml"
    )
    assert hindsight_entry


def test_site_yml_wires_the_migration_gate_before_the_isolated_block() -> None:
    hindsight_plays = yaml.safe_load(HINDSIGHT_PLAYBOOK.read_text())
    rolling_play = next(play for play in hindsight_plays if play["name"] == "Configure Hindsight agent-memory service")
    assert rolling_play["max_fail_percentage"] == 0
    assert rolling_play["serial"] == 1
    pre_task_names = [t["name"] for t in rolling_play["pre_tasks"]]
    gates_task = next(t for t in rolling_play["pre_tasks"] if t["name"].startswith("Run the Hindsight"))
    assert gates_task["ansible.builtin.import_tasks"] == "tasks/hindsight_lifecycle_gates.yml"
    # Precedes the role's normal (rescue-wrapped) entry, after the pool gate.
    pool_gate_index = pre_task_names.index("Gate on pool-member reachability")
    gates_index = pre_task_names.index(gates_task["name"])
    assert pool_gate_index < gates_index


def test_lifecycle_gates_file_uses_include_role_so_role_defaults_resolve() -> None:
    # include_role (not import_tasks on the role's raw task path) is
    # load-bearing: it is what makes the role's own defaults/main.yml (image
    # tag, db_url, the pre-migration backup dir) resolve before this fires
    # in pre_tasks, ahead of `tasks:` where the role is otherwise entered.
    gates = yaml.safe_load((REPO_ROOT / "playbooks/tasks/hindsight_lifecycle_gates.yml").read_text())
    names = [t["name"] for t in gates]
    assert "Run the Hindsight database migration once, before any replica redeploys" in names
    assert "Decommission Hindsight worker ids no longer present in inventory" not in names
    migration = next(t for t in gates if t["name"].startswith("Run the Hindsight database migration"))
    assert migration["ansible.builtin.include_role"] == {
        "name": "jacobpevans.hermes.hindsight_docker",
        "tasks_from": "run_db_migration.yml",
    }


def test_decommission_runs_from_its_own_final_play_not_serial_one() -> None:
    # B1: a per-batch pre_tasks placement (serial: 1) let the decommission
    # gate race a same-batch inventory rename. It now lives in a SEPARATE,
    # non-serial play that runs after every batch of the rolling play above
    # has redeployed and passed its health check.
    hindsight_plays = yaml.safe_load(HINDSIGHT_PLAYBOOK.read_text())
    decommission_play = next(
        play for play in hindsight_plays
        if play["name"] == "Decommission stale Hindsight worker ids after every replica has redeployed"
    )
    rolling_play = next(play for play in hindsight_plays if play["name"] == "Configure Hindsight agent-memory service")
    assert hindsight_plays.index(decommission_play) > hindsight_plays.index(rolling_play)
    assert decommission_play["hosts"] == "hindsight_group"
    assert "serial" not in decommission_play
    task_names = [t["name"] for t in decommission_play["tasks"]]
    assert "Decommission Hindsight worker ids no longer present in inventory" in task_names
    decommission_task = next(
        t for t in decommission_play["tasks"] if t["name"].startswith("Decommission Hindsight worker ids")
    )
    assert decommission_task["ansible.builtin.include_role"] == {
        "name": "jacobpevans.hermes.hindsight_docker",
        "tasks_from": "decommission_stale_workers.yml",
    }
    assert "hindsight_service_enabled" in decommission_task["when"]
