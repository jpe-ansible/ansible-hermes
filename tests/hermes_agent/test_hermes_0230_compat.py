from __future__ import annotations

from _role_files import role_defaults
from test_context_limits import ROLE_ROOT


# Literal version pins are not asserted here: Renovate owns them, and the
# installer-checksum workflow checks the installer hash against the pinned tag.
def test_hermes_release_tag_derives_from_the_pinned_version() -> None:
    defaults = role_defaults(ROLE_ROOT)
    assert defaults["hermes_agent_version_tag"] == "v{{ hermes_agent_version }}"


def test_browser_settings_are_configured_in_yaml_not_legacy_environment() -> None:
    role = ROLE_ROOT
    for template in ("hermes-env.j2", "hermes-env-profile.j2"):
        rendered = (role / "templates" / template).read_text()
        assert "AGENT_BROWSER_" not in rendered
        assert "BROWSER_INACTIVITY_TIMEOUT" not in rendered
