import json

import pytest


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_groups")


def test_parse_keys_by_name(check):
    raw = [{"name": "customer-a", "active_victims": []}]
    section = check.parse_flowwler_groups([[json.dumps(raw)]])
    assert set(section) == {"customer-a"}


def test_check_no_victims_is_ok(check):
    State = check.State
    section = {"customer-a": {"name": "customer-a", "active_victims": []}}
    results = list(check.check_flowwler_groups("customer-a", check.DEFAULT_PARAMS, section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.OK
    assert "No active victims" in result.summary


def test_check_all_holddown_default_is_ok(check):
    State = check.State
    section = {
        "customer-a": {
            "name": "customer-a",
            "active_victims": [
                {
                    "victim_ip": "198.51.100.1",
                    "phase": "hold-down",
                    "current_level": 0,
                    "mitigation_types": [],
                }
            ],
        }
    }
    results = list(check.check_flowwler_groups("customer-a", check.DEFAULT_PARAMS, section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.OK
    assert "hold-down" in result.summary


def test_check_any_active_default_is_warn(check):
    State = check.State
    section = {
        "customer-a": {
            "name": "customer-a",
            "active_victims": [
                {
                    "victim_ip": "198.51.100.1",
                    "phase": "hold-down",
                    "current_level": 0,
                    "mitigation_types": [],
                },
                {
                    "victim_ip": "198.51.100.2",
                    "phase": "active",
                    "current_level": 1,
                    "mitigation_types": ["blackhole"],
                },
            ],
        }
    }
    results = list(check.check_flowwler_groups("customer-a", check.DEFAULT_PARAMS, section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.WARN
    assert "2 active victim(s)" in result.summary


def test_check_active_state_is_configurable(check):
    State = check.State
    section = {
        "customer-a": {
            "name": "customer-a",
            "active_victims": [{"victim_ip": "198.51.100.1", "phase": "active", "current_level": 0}],
        }
    }
    results = list(
        check.check_flowwler_groups(
            "customer-a",
            {"active_state": int(State.CRIT), "holddown_state": int(State.OK)},
            section,
        )
    )
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.CRIT


def test_check_emits_active_victims_metric(check):
    section = {
        "customer-a": {
            "name": "customer-a",
            "active_victims": [
                {"victim_ip": "198.51.100.1", "phase": "active", "current_level": 0},
                {"victim_ip": "198.51.100.2", "phase": "hold-down", "current_level": 0},
            ],
        }
    }
    results = list(check.check_flowwler_groups("customer-a", check.DEFAULT_PARAMS, section))
    metrics = [r for r in results if isinstance(r, check.Metric)]
    assert any(m.name == "active_victims" and m.value == 2 for m in metrics)


def test_check_unknown_item(check):
    State = check.State
    results = list(check.check_flowwler_groups("missing", check.DEFAULT_PARAMS, {}))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.UNKNOWN


def test_check_filters_non_dict_victim_entries(check):
    State = check.State
    section = {
        "customer-a": {
            "name": "customer-a",
            "active_victims": [
                {"victim_ip": "198.51.100.1", "phase": "hold-down", "current_level": 0},
                "not-a-dict",
            ],
        }
    }
    results = list(check.check_flowwler_groups("customer-a", check.DEFAULT_PARAMS, section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    metrics = [r for r in results if isinstance(r, check.Metric)]
    assert result.state == State.OK
    assert "1 active victim(s)" in result.summary
    assert any(m.name == "active_victims" and m.value == 1 for m in metrics)
