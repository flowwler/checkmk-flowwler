"""Smoke test for the shared test harness (conftest.py)."""

import sys

from conftest import _install_cmk_stub


def test_install_cmk_stub_registers_module():
    _install_cmk_stub()
    assert "cmk.agent_based.v2" in sys.modules
    mod = sys.modules["cmk.agent_based.v2"]
    assert mod.State.OK == 0
    assert mod.State.CRIT == 2


def test_install_cmk_stub_is_idempotent():
    _install_cmk_stub()
    first = sys.modules["cmk.agent_based.v2"]
    _install_cmk_stub()
    second = sys.modules["cmk.agent_based.v2"]
    assert first is second
