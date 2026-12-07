import json

import pytest


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_mitigations")


def test_parse_filters_non_dict_entries(check):
    raw = [{"type": "blackhole"}, "not-a-dict", {"type": "flowspec"}]
    section = check.parse_flowwler_mitigations([[json.dumps(raw)]])
    assert len(section) == 2


def test_parse_empty_string_table_is_empty_list(check):
    assert check.parse_flowwler_mitigations([]) == []


def test_discover_always_yields_one_service(check):
    assert len(list(check.discover_flowwler_mitigations([]))) == 1
    assert len(list(check.discover_flowwler_mitigations([{"type": "blackhole"}]))) == 1


def test_check_empty_is_ok(check):
    State = check.State
    results = list(check.check_flowwler_mitigations([]))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert result.state == State.OK
    assert "No active mitigations" in result.summary


def test_check_breaks_down_by_type_and_source(check):
    section = [
        {"type": "blackhole", "source": "auto"},
        {"type": "blackhole", "source": "manual"},
        {"type": "flowspec", "source": "auto"},
    ]
    results = list(check.check_flowwler_mitigations(section))
    result = [r for r in results if isinstance(r, check.Result)][0]
    assert "2 blackhole" in result.summary
    assert "1 flowspec" in result.summary
    assert "2 auto" in result.details


def test_check_emits_active_mitigations_metric(check):
    section = [{"type": "blackhole", "source": "auto"}]
    results = list(check.check_flowwler_mitigations(section))
    metrics = [r for r in results if isinstance(r, check.Metric)]
    assert any(m.name == "active_mitigations" and m.value == 1 for m in metrics)
