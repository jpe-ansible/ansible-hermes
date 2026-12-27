"""Verify both delivery footers and the shared prompt contract."""

from __future__ import annotations

from _collection_files import role_dir
from _role_files import role_tasks_text

ROLE = role_dir("hermes_agent")


def test_the_footer_task_picks_the_catalog_contract_and_delivery_footer() -> None:
    """The footer text lives in the prompt catalog, not in this role. Pins
    that the append task loads the shared contract plus the report delivery
    footer when report_every_run is true and the silent delivery footer
    otherwise."""
    task = role_tasks_text(ROLE, "reconcile_direct_cron.yml")
    assert "hermes-direct-cron-contract.md" in task
    assert "hermes-direct-cron-delivery-report.md" in task
    assert "hermes-direct-cron-delivery-silent.md" in task
    assert "item.report_every_run | default(false) | bool" in task
    assert not (ROLE / "templates" / "direct-cron-footer.md.j2").exists()
