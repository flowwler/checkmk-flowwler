import json

import pytest


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_status")


def test_parse_missing_string_table_is_none(check):
    assert check.parse_flowwler_status([]) is None


def test_parse_valid_status(check):
    raw = {"version": "v26.08.17", "dry_run": False, "uptime_seconds": 3661}
    assert check.parse_flowwler_status([[json.dumps(raw)]]) == raw


def test_parse_null_payload_is_none(check):
    assert check.parse_flowwler_status([["null"]]) is None


def test_discover_yields_service_when_present(check):
    services = list(check.discover_flowwler_status({"version": "v1"}))
    assert len(services) == 1


def test_discover_no_service_when_absent(check):
    assert list(check.discover_flowwler_status(None)) == []


def test_check_no_reload_since_startup_is_ok(check):
    State = check.State
    section = {"version": "v1", "uptime_seconds": 60, "dry_run": False}
    results = list(check.check_flowwler_status(section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.OK
    assert "No reload since startup" in result.details


def test_check_last_reload_success_is_ok(check):
    State = check.State
    section = {
        "version": "v1",
        "uptime_seconds": 60,
        "last_reload": {
            "trigger": "API",
            "success": True,
            "completed_at": "2026-03-25T10:15:02Z",
        },
    }
    results = list(check.check_flowwler_status(section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.OK
    assert "succeeded" in result.details


def test_check_last_reload_failure_is_crit(check):
    State = check.State
    section = {
        "version": "v1",
        "uptime_seconds": 60,
        "last_reload": {
            "trigger": "SIGHUP",
            "success": False,
            "error": "validation: gobgp: local_asn is required",
        },
    }
    results = list(check.check_flowwler_status(section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.CRIT
    assert "local_asn is required" in result.summary


def test_check_missing_section_is_unknown(check):
    State = check.State
    results = list(check.check_flowwler_status(None))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.UNKNOWN


def test_check_malformed_last_reload_is_unknown(check):
    State = check.State
    section = {"version": "v1", "uptime_seconds": 60, "last_reload": "pending"}
    results = list(check.check_flowwler_status(section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.UNKNOWN


def test_check_unhealthy_is_crit_with_failing_components(check):
    section = {
        "version": "v1",
        "uptime_seconds": 60,
        "_health": {"status": "unhealthy", "failing": ["bgp", "ingest"]},
    }
    results = list(check.check_flowwler_status(section))
    crit = [r for r in results if r.state == check.State.CRIT]
    assert crit
    assert "bgp" in crit[0].summary and "ingest" in crit[0].summary


def test_check_healthy_health_block_is_ok(check):
    section = {"version": "v1", "uptime_seconds": 60, "_health": {"status": "ok"}}
    results = list(check.check_flowwler_status(section))
    assert all(r.state == check.State.OK for r in results)


def test_check_unhealthy_and_fetch_failed_reports_both(check):
    section = {
        "_fetch_failed": "timed out",
        "_health": {"status": "unhealthy", "failing": ["bgp"]},
    }
    states = [r.state for r in check.check_flowwler_status(section)]
    assert check.State.CRIT in states and check.State.UNKNOWN in states
