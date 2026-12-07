import datetime
import json

import pytest

HOUR = 3600
NOW = 1_774_000_000  # fixed reference "now" for deterministic hours math


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_prefix_sources")


def _iso(epoch: float) -> str:
    return datetime.datetime.fromtimestamp(epoch, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def test_item_combines_group_and_source(check):
    assert check._item_for({"group": "customer-a", "source": "irr"}) == "customer-a/irr"


def test_item_falls_back_to_whichever_is_present(check):
    assert check._item_for({"group": "customer-a"}) == "customer-a/"
    assert check._item_for({"source": "irr"}) == "/irr"


def test_item_no_collision_between_group_only_and_combined(check):
    group_only = check._item_for({"group": "customer-a"})
    source_only = check._item_for({"source": "customer-a"})
    combined = check._item_for({"group": "a", "source": "customer-a"})
    assert len({group_only, source_only, combined}) == 3


def test_parse_keys_by_item(check):
    raw = [{"group": "customer-a", "source": "irr", "ipv4_routes": 1}]
    section = check.parse_flowwler_prefix_sources([[json.dumps(raw)]])
    assert set(section) == {"customer-a/irr"}


def test_parse_rfc3339_roundtrip(check):
    assert check.parse_rfc3339("2026-03-25T08:00:00Z") is not None


def test_parse_rfc3339_invalid_is_none(check):
    assert check.parse_rfc3339("not-a-date") is None
    assert check.parse_rfc3339(None) is None


def test_check_fresh_is_ok(check):
    State = check.State
    section = {
        "customer-a/irr": {
            "group": "customer-a",
            "source": "irr",
            "last_refresh_at": _iso(NOW - HOUR),
            "ipv4_routes": 10,
            "ipv6_routes": 2,
        }
    }
    results = list(
        check._check_prefix_source("customer-a/irr", check.DEFAULT_PARAMS, section, NOW)
    )
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.OK


def test_check_stale_beyond_warn_is_warn(check):
    State = check.State
    section = {
        "customer-a/irr": {
            "group": "customer-a",
            "source": "irr",
            "last_refresh_at": _iso(NOW - 25 * HOUR),
        }
    }
    results = list(
        check._check_prefix_source("customer-a/irr", check.DEFAULT_PARAMS, section, NOW)
    )
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.WARN


def test_check_stale_beyond_crit_is_crit(check):
    State = check.State
    section = {
        "customer-a/irr": {
            "group": "customer-a",
            "source": "irr",
            "last_refresh_at": _iso(NOW - 73 * HOUR),
        }
    }
    results = list(
        check._check_prefix_source("customer-a/irr", check.DEFAULT_PARAMS, section, NOW)
    )
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.CRIT


def test_check_no_refresh_recorded_is_unknown(check):
    State = check.State
    section = {"customer-a/irr": {"group": "customer-a", "source": "irr"}}
    results = list(
        check._check_prefix_source("customer-a/irr", check.DEFAULT_PARAMS, section, NOW)
    )
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.UNKNOWN


def test_check_unknown_item(check):
    State = check.State
    results = list(check._check_prefix_source("missing", check.DEFAULT_PARAMS, {}, NOW))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.UNKNOWN


def test_check_emits_resolve_duration_metric(check):
    section = {
        "customer-a/irr": {
            "group": "customer-a",
            "source": "irr",
            "last_refresh_at": _iso(NOW - HOUR),
            "resolve_duration_seconds": 1.23,
        }
    }
    results = list(
        check._check_prefix_source("customer-a/irr", check.DEFAULT_PARAMS, section, NOW)
    )
    metrics = [r for r in results if isinstance(r, check.Metric)]
    assert any(
        m.name == "prefix_resolve_duration_seconds" and m.value == 1.23 for m in metrics
    )


@pytest.mark.parametrize("extra", [
    {},
    {"last_refresh_at": "0001-01-01T00:00:00Z"},
    {"last_refresh_at": None},
    {"last_refresh_at": ""},
])
def test_check_missing_or_zero_refresh_is_unknown(check, extra):
    section = {"g/irr": {"group": "g", "source": "irr", **extra}}
    results = list(check._check_prefix_source("g/irr", check.DEFAULT_PARAMS, section, NOW))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == check.State.UNKNOWN
    assert "No successful refresh" in result.summary
