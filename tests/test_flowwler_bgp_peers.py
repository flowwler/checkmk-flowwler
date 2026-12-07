import json

import pytest


@pytest.fixture(scope="module")
def check(load_check):
    return load_check("flowwler_bgp_peers")


def test_parse_keys_by_neighbor(check):
    raw = [{"neighbor_address": "192.0.2.1", "established": True}]
    section = check.parse_flowwler_bgp_peers([[json.dumps(raw)]])
    assert set(section) == {"192.0.2.1"}


def test_check_established_is_ok(check):
    State = check.State
    section = {
        "192.0.2.1": {"established": True, "peer_asn": 65001, "session_state": "established"}
    }
    results = list(check.check_flowwler_bgp_peers("192.0.2.1", check.DEFAULT_PARAMS, section))
    assert results[0].state == State.OK
    assert "65001" in results[0].summary


def test_check_not_established_default_is_crit(check):
    State = check.State
    section = {"192.0.2.1": {"established": False, "peer_asn": 65001, "session_state": "active"}}
    results = list(check.check_flowwler_bgp_peers("192.0.2.1", check.DEFAULT_PARAMS, section))
    assert results[0].state == State.CRIT
    assert "active" in results[0].summary


def test_check_not_established_configured_state(check):
    State = check.State
    section = {"192.0.2.1": {"established": False, "session_state": "idle"}}
    results = list(
        check.check_flowwler_bgp_peers(
            "192.0.2.1", {"not_established_state": int(State.WARN)}, section
        )
    )
    assert results[0].state == State.WARN


def test_check_unknown_item(check):
    State = check.State
    results = list(check.check_flowwler_bgp_peers("missing", check.DEFAULT_PARAMS, {}))
    assert results[0].state == State.UNKNOWN


PEER = {"neighbor_address": "192.0.2.9", "peer_asn": 64512, "session_state": "ESTABLISHED",
        "established": True, "sent_updates": 3, "received_updates": 4}


def test_peer_key_names_contract(check):
    """Pins the snake_case keys of /api/v1/bgp/peers."""
    section = check.parse_flowwler_bgp_peers([[json.dumps([PEER])]])
    assert set(section) == {"192.0.2.9"}
    result = list(check.check_flowwler_bgp_peers("192.0.2.9", check.DEFAULT_PARAMS, section))[0]
    assert result.state == check.State.OK
    assert "AS64512" in result.summary
    assert "sent updates: 3" in result.details and "received updates: 4" in result.details


def test_peer_without_neighbor_address_is_skipped(check):
    raw = [{"NeighborAddress": "192.0.2.8", "established": True}, {"established": True}, PEER]
    section = check.parse_flowwler_bgp_peers([[json.dumps(raw)]])
    assert set(section) == {"192.0.2.9"}
