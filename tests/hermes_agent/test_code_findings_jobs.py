"""The code-findings jobs reach their tool servers but no shell, and share one prompt opening."""

from __future__ import annotations

from _role_files import role_defaults
from test_profile_contract import ROLE_ROOT


def _jobs() -> list[dict]:
    return role_defaults(ROLE_ROOT)["hermes_agent_direct_cron_jobs_code_findings"]


def test_every_job_names_the_repository_for_its_task() -> None:
    assert all("fix_repo" in job["prompt_tail"] for job in _jobs())
