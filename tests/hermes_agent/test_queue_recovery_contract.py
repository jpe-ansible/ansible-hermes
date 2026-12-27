from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLAYBOOK = REPO_ROOT / "playbooks" / "recover-hermes-queue.yml"
BOARD_TASKS = REPO_ROOT / "playbooks" / "tasks" / "recover-hermes-queue-board.yml"


def test_queue_recovery_requires_confirmation_and_uses_native_archival() -> None:
    playbook = PLAYBOOK.read_text()

    assert "hermes_queue_recovery_confirm: false" in playbook
    assert "kanban boards list --json" in playbook
    assert "include_tasks: tasks/recover-hermes-queue-board.yml" in playbook
    assert "include_role:\n        name: jacobpevans.hermes.hermes_agent" in playbook
    assert "cron remove {{ item.id }}" in playbook
    assert "Clear stale Hermes cron desired-state markers" in playbook
    assert "hermes_queue_recovery_expected_cron_names" in playbook
    assert "retries: 5" in playbook
    assert "until: >-" in playbook
    assert "kanban gc" not in playbook
    assert "archive {{ item }} --rm" not in BOARD_TASKS.read_text()


def test_queue_recovery_archives_each_board_before_reconciling() -> None:
    tasks = BOARD_TASKS.read_text()

    assert "kanban --board {{ hermes_queue_recovery_board.slug }} list --json" in tasks
    assert "kanban --board {{ hermes_queue_recovery_board.slug }} archive" in tasks
    assert "hermes_queue_recovery_task_ids | join(' ')" in tasks
    assert "Assert no active tasks remain" in tasks
