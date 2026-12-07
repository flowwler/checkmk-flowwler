"""The GUI plugin that puts the flowwler icon on flowwler services."""

import runpy
import sys
import types
from pathlib import Path

import pytest

PLUGIN = Path(__file__).parent.parent / "web" / "plugins" / "icons" / "flowwler.py"


@pytest.fixture
def icon(monkeypatch):
    registry = types.SimpleNamespace(register=lambda cls: cls)
    module = types.ModuleType("cmk.gui.views.icon")
    module.Icon = object
    module.icon_and_action_registry = registry
    for name in ("cmk", "cmk.gui", "cmk.gui.views"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "cmk.gui.views.icon", module)
    return runpy.run_path(str(PLUGIN))["FlowwlerIcon"]()


def test_flowwler_service_gets_the_icon(icon):
    row = {"service_check_command": "check_mk-flowwler_status"}
    assert icon.render("service", row, [], {}) == ("flowwler", "flowwler", None)


@pytest.mark.parametrize("what,row", [
    ("service", {"service_check_command": "check_mk-uptime"}),
    ("host", {"host_check_command": "check-mk-host-smart"}),
])
def test_everything_else_gets_none(icon, what, row):
    assert icon.render(what, row, [], {}) is None
