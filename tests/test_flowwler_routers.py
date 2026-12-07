import json

import pytest


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_routers")


def test_parse_keys_by_router(check):
    raw = [{"router": "192.0.2.1", "up": True}, {"router": "192.0.2.2", "up": False}]
    section = check.parse_flowwler_routers([[json.dumps(raw)]])
    assert set(section) == {"192.0.2.1", "192.0.2.2"}


def test_parse_skips_entries_without_router_name(check):
    raw = [{"up": True}, {"router": "192.0.2.1", "up": True}]
    section = check.parse_flowwler_routers([[json.dumps(raw)]])
    assert set(section) == {"192.0.2.1"}


def test_discover_one_per_router(check):
    section = {"192.0.2.1": {}, "192.0.2.2": {}}
    services = list(check.discover_flowwler_routers(section))
    assert {s.item for s in services} == {"192.0.2.1", "192.0.2.2"}


def test_check_up_is_ok(check):
    State = check.State
    section = {"192.0.2.1": {"up": True, "protocol": "netflow", "sampling_rate": 1000}}
    results = list(check.check_flowwler_routers("192.0.2.1", check.DEFAULT_PARAMS, section))
    assert results[0].state == State.OK
    assert "1000" in results[0].summary


def test_check_down_default_is_crit(check):
    State = check.State
    section = {"192.0.2.1": {"up": False, "protocol": "netflow"}}
    results = list(check.check_flowwler_routers("192.0.2.1", check.DEFAULT_PARAMS, section))
    assert results[0].state == State.CRIT


def test_check_down_uses_configured_state(check):
    State = check.State
    section = {"192.0.2.1": {"up": False, "protocol": "netflow"}}
    results = list(
        check.check_flowwler_routers("192.0.2.1", {"down_state": int(State.WARN)}, section)
    )
    assert results[0].state == State.WARN


def test_check_unknown_item(check):
    State = check.State
    results = list(check.check_flowwler_routers("missing", check.DEFAULT_PARAMS, {}))
    assert results[0].state == State.UNKNOWN


@pytest.mark.parametrize("router", [
    {"up": True, "protocol": "netflow"},
    {"up": True, "protocol": "netflow", "sampling_rate": 0},
])
def test_check_missing_or_zero_sampling_rate_shows_unknown(check, router):
    section = {"192.0.2.1": router}
    result = list(check.check_flowwler_routers("192.0.2.1", check.DEFAULT_PARAMS, section))[0]
    assert result.state == check.State.OK
    assert "sampling unknown" in result.summary
    assert "1:0" not in result.summary
