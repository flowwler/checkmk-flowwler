import json

import pytest


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_notification_targets")


def test_parse_keys_by_name(check):
    raw = [{"name": "ops-pagerduty", "type": "pagerduty"}]
    section = check.parse_flowwler_notification_targets([[json.dumps(raw)]])
    assert set(section) == {"ops-pagerduty"}


def test_last_attempt_failed_no_error_is_false(check):
    assert check._last_attempt_failed({}) is False


def test_last_attempt_failed_true_whenever_error_present(check):
    # The API omits last_error when the last attempt succeeded, so the
    # timestamps must not affect the result.
    assert check._last_attempt_failed({"last_error": "boom"}) is True
    assert (
        check._last_attempt_failed(
            {"last_error": "boom", "last_succeeded_at": "2026-03-29T10:00:00Z"}
        )
        is True
    )
    assert (
        check._last_attempt_failed(
            {
                "last_error": "boom",
                "last_fired_at": "2026-03-29T09:00:00Z",
                "last_succeeded_at": "2026-03-29T10:00:00Z",
            }
        )
        is True
    )


def test_check_never_fired_is_ok(check):
    State = check.State
    section = {"ops": {"type": "webhook", "scope": "global"}}
    results = list(
        check.check_flowwler_notification_targets("ops", check.DEFAULT_PARAMS, section)
    )
    assert results[0].state == State.OK
    assert "No delivery attempts yet" in results[0].summary


def test_check_last_attempt_succeeded_is_ok(check):
    State = check.State
    section = {
        "ops": {
            "type": "webhook",
            "scope": "global",
            "last_fired_at": "2026-03-29T10:05:02Z",
            "last_succeeded_at": "2026-03-29T10:05:02Z",
        }
    }
    results = list(
        check.check_flowwler_notification_targets("ops", check.DEFAULT_PARAMS, section)
    )
    assert results[0].state == State.OK
    assert "succeeded" in results[0].summary


def test_check_last_attempt_failed_default_is_crit(check):
    State = check.State
    section = {
        "ops": {
            "type": "pagerduty",
            "scope": "global",
            "last_fired_at": "2026-03-29T10:05:02Z",
            "last_succeeded_at": "2026-03-28T10:05:02Z",
            "last_error": "connection refused",
        }
    }
    results = list(
        check.check_flowwler_notification_targets("ops", check.DEFAULT_PARAMS, section)
    )
    assert results[0].state == State.CRIT
    assert "connection refused" in results[0].summary


def test_check_failure_state_is_configurable(check):
    State = check.State
    section = {"ops": {"type": "slack", "scope": "global", "last_error": "connection refused"}}
    results = list(
        check.check_flowwler_notification_targets(
            "ops", {"delivery_failure_state": int(State.WARN)}, section
        )
    )
    assert results[0].state == State.WARN


def test_check_unknown_item(check):
    State = check.State
    results = list(
        check.check_flowwler_notification_targets("missing", check.DEFAULT_PARAMS, {})
    )
    assert results[0].state == State.UNKNOWN
