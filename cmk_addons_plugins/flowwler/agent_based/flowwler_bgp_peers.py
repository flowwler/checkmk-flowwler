"""checkmk check plugin: flowwler BGP peer session status.

One service per configured BGP peer.
Service name: "flowwler BGP Peer <neighbor>"
"""

from typing import Any, Dict, Mapping, Optional

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Result,
    Service,
    State,
    StringTable,
)

from ._common import FETCH_FAILED_KEY, item_missing_result, parse_list_section

Peer = Dict[str, Any]
Section = Dict[str, Peer]


DEFAULT_PARAMS: Dict[str, Any] = {"not_established_state": int(State.CRIT)}


def parse_flowwler_bgp_peers(string_table: StringTable) -> Section:
    return parse_list_section(string_table, "neighbor_address")


def discover_flowwler_bgp_peers(section: Section) -> DiscoveryResult:
    for neighbor in section:
        if neighbor == FETCH_FAILED_KEY:
            continue
        yield Service(item=neighbor)


def check_flowwler_bgp_peers(
    item: str, params: Mapping[str, Any], section: Section
) -> CheckResult:
    peer: Optional[Peer] = section.get(item)
    if peer is None:
        yield item_missing_result(section, "Peer not found in flowwler configuration")
        return

    asn = peer.get("peer_asn", "unknown")
    session_state = peer.get("session_state", "unknown")
    details = (
        f"ASN: {asn}, sent updates: {peer.get('sent_updates', 0)}, "
        f"received updates: {peer.get('received_updates', 0)}"
    )

    if peer.get("established", False):
        yield Result(state=State.OK, summary=f"Established (AS{asn})", details=details)
        return

    state = State(params.get("not_established_state", DEFAULT_PARAMS["not_established_state"]))
    yield Result(state=state, summary=f"Session state: {session_state}", details=details)


agent_section_flowwler_bgp_peers = AgentSection(
    name="flowwler_bgp_peers",
    parse_function=parse_flowwler_bgp_peers,
)

check_plugin_flowwler_bgp_peers = CheckPlugin(
    name="flowwler_bgp_peers",
    service_name="flowwler BGP Peer %s",
    discovery_function=discover_flowwler_bgp_peers,
    check_function=check_flowwler_bgp_peers,
    check_ruleset_name="flowwler_bgp_peers",
    check_default_parameters=DEFAULT_PARAMS,
)
