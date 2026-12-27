from __future__ import annotations
from test_profile_contract import ROLE_ROOT


def test_both_soul_writers_render_only_the_composition_template() -> None:
    for task_file in ("profiles.yml", "source_guard_check_file.yml"):
        text = (ROLE_ROOT / "tasks" / task_file).read_text()
        assert text.count("soul-composition.j2") == 1, task_file
        assert "soul-app-docs.md.j2" not in text, task_file
