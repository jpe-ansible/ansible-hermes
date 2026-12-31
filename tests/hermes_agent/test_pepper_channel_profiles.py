"""Pepper's channel profiles: what each one may reach, and the one field that switches them on."""

import json

import pytest
import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar, trust_as_template
from jinja2.nativetypes import NativeEnvironment

from _collection_files import REPO_ROOT
from test_eval_profile_contract import _render_config

VARS = yaml.safe_load(
    (REPO_ROOT / "inventory/group_vars/hermes_agent_group/95-pepper-profiles.yml").read_text())
ROWS = {row["name"]: row for row in VARS["hermes_agent_pepper_profile_rows"]}


@pytest.mark.parametrize(("identity", "channels", "expected"), [
    ("pepper", {}, []),
    ("pepper", {"inventory": "C0"}, ["inventory"]),
    ("pepper", {"inventory": "C0", "muse-desk": "C1"}, ["inventory", "muse-desk"]),
    ("hermes", {"inventory": "C0"}, []),
])
def test_a_profile_exists_only_while_pepper_has_a_channel_for_it(identity, channels, expected):
    rows = NativeEnvironment().from_string(VARS["hermes_agent_isolated_profiles"]).render(
        hermes_agent_identity=identity, hermes_agent_slack_profile_channels=channels,
        hermes_agent_pepper_profile_rows=list(ROWS.values()))
    assert [row["name"] for row in rows] == expected


@pytest.mark.parametrize(("identity", "extra"), [
    ("pepper", ["homebox.example.test", "mcp.example.test"]), ("donna", [])])
def test_only_peppers_proxy_admits_homebox_and_the_tool_gateway(identity, extra, monkeypatch):
    monkeypatch.setenv("PROXMOX_SUBDOMAIN", "example.test")
    values = {name: trust_as_template(VARS[name]) for name in ("hermes_agent_homebox_host",)}
    values |= {"hermes_agent_identity": identity, "hermes_agent_install_egress_hosts": ["pypi.org"]}
    source = trust_as_template(VARS["hermes_agent_isolated_install_egress_hosts"])
    assert Templar(loader=DataLoader(), variables=values).template(source) == ["pypi.org", *extra]


def test_the_homebox_tools_hold_no_delete_import_export_or_file_writer():
    tools = VARS["hermes_agent_pepper_homebox_server"]["tools"]
    risky = ("delete_", "import_", "export_", "get_attachment", "generate_", "qr")
    assert not [tool for tool in tools if tool.startswith(risky)]


def _config(name):
    return _render_config(
        ROWS[name], "hindsight", hermes_agent_isolated_profiles=list(ROWS.values()),
        hermes_agent_local_mcp_dir="/opt/mcp",
        hermes_agent_local_mcp_servers={"homebox": VARS["hermes_agent_pepper_homebox_server"]})


def test_the_inventory_profile_reads_photos_with_two_models_and_reaches_homebox_only():
    config = _config("inventory")
    assert config["model"]["supports_vision"] is True
    assert config["agent"]["image_input_mode"] == "native"
    assert config["auxiliary"]["vision"]["model"] == "ocr"
    assert config["platform_toolsets"]["slack"] == ["todo", "vision"]
    assert "vision" not in config["agent"]["disabled_toolsets"]
    assert {"file", "terminal", "web", "memory", "session_search"} <= set(config["agent"]["disabled_toolsets"])
    assert list(config["mcp_servers"]) == ["homebox"]
    assert "Basement" in config["agent"]["system_prompt"]
    assert "HOMEBOX_TOKEN: ${HOMEBOX_TOKEN}" in yaml.safe_dump(config["mcp_servers"]["homebox"]["env"])


@pytest.mark.parametrize(("name", "expected"), [
    ("inventory", {"local-review-fixture", "ocr"}), ("muse-desk", {"local-review-fixture"})])
def test_every_model_of_a_profile_is_the_locked_profile_model_or_the_reader(name, expected):
    config = _config(name)
    assert {config["model"]["default"], config["compression"]["summary_model"],
            *(task["model"] for task in config["auxiliary"].values())} == expected


def test_each_profile_starts_with_peppers_router_key_and_switches_to_its_own():
    bao = {"pepper_llm_router_key": "hers", "hermes_inventory_llm_router_key": "own"}
    source = trust_as_template(VARS["hermes_agent_isolated_profile_secrets"])
    for own_keys, expected in ((False, "hers"), (True, "own")):
        values = {"hermes_agent_bao": bao, "hermes_agent_pepper_profile_router_keys": own_keys}
        secrets = Templar(loader=DataLoader(), variables=values).template(source)
        assert secrets["hermes_inventory_llm_router_key"] == expected


def test_the_muse_desk_has_no_tools_and_no_memory():
    config = _config("muse-desk")
    assert "client" in config["agent"]["system_prompt"]
    assert config["platform_toolsets"]["slack"] == ["todo"]
    assert "mcp_servers" not in config
    assert config["memory"]["provider"] == "builtin" and config["memory"]["memory_enabled"] is False
    disabled = set(config["agent"]["disabled_toolsets"])
    assert {"file", "terminal", "web", "vision", "memory", "session_search"} <= disabled
    assert "homebox" not in json.dumps(config).lower()
