"""Failed list-section fetches (agent marker) must surface as UNKNOWN."""

import json

import pytest

KEYED = [
    ("flowwler_routers", "parse_flowwler_routers", "discover_flowwler_routers",
     "check_flowwler_routers", True),
    ("flowwler_bgp_peers", "parse_flowwler_bgp_peers", "discover_flowwler_bgp_peers",
     "check_flowwler_bgp_peers", True),
    ("flowwler_notification_targets", "parse_flowwler_notification_targets",
     "discover_flowwler_notification_targets", "check_flowwler_notification_targets", True),
    ("flowwler_prefix_sources", "parse_flowwler_prefix_sources",
     "discover_flowwler_prefix_sources", "check_flowwler_prefix_sources", True),
    ("flowwler_groups", "parse_flowwler_groups", "discover_flowwler_groups",
     "check_flowwler_groups", True),
]

MARKER = json.dumps({"_fetch_failed": "timed out"})


@pytest.mark.parametrize("name,parse,discover,check_fn,_k", KEYED)
def test_failed_section_discovers_nothing_and_checks_unknown(load_check, name, parse, discover, check_fn, _k):
    mod = load_check(name)
    section = getattr(mod, parse)([[MARKER]])
    assert list(getattr(mod, discover)(section)) == []
    results = list(getattr(mod, check_fn)("anything", mod.DEFAULT_PARAMS, section))
    assert results[0].state == mod.State.UNKNOWN
    assert "fetch failed" in results[0].summary.lower()
    assert "timed out" in results[0].summary


def test_mitigations_failed_is_unknown(load_check):
    mod = load_check("flowwler_mitigations")
    section = mod.parse_flowwler_mitigations([[MARKER]])
    assert len(list(mod.discover_flowwler_mitigations(section))) == 1
    results = list(mod.check_flowwler_mitigations(section))
    assert results[0].state == mod.State.UNKNOWN
    assert "fetch failed" in results[0].summary.lower()


def test_mitigations_empty_list_still_ok(load_check):
    mod = load_check("flowwler_mitigations")
    section = mod.parse_flowwler_mitigations([["[]"]])
    results = [r for r in mod.check_flowwler_mitigations(section) if isinstance(r, mod.Result)]
    assert results[0].state == mod.State.OK


def test_status_failed_is_unknown_but_discovered(load_check):
    mod = load_check("flowwler_status")
    section = mod.parse_flowwler_status([[MARKER]])
    assert len(list(mod.discover_flowwler_status(section))) == 1
    results = [r for r in mod.check_flowwler_status(section)]
    assert results[0].state == mod.State.UNKNOWN
    assert "fetch failed" in results[0].summary.lower()
