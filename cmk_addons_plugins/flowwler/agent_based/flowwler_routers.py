"""checkmk check plugin: flowwler flow exporter (router) liveness.

One service per flow exporter (NetFlow/IPFIX/sFlow) flowwler has seen.
Service name: "flowwler Router <router>"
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

Router = Dict[str, Any]
Section = Dict[str, Router]

DEFAULT_PARAMS: Dict[str, Any] = {"down_state": int(State.CRIT)}


def parse_flowwler_routers(string_table: StringTable) -> Section:
    return parse_list_section(string_table, "router")


def discover_flowwler_routers(section: Section) -> DiscoveryResult:
    for name in section:
        if name == FETCH_FAILED_KEY:
            continue
        yield Service(item=name)


def check_flowwler_routers(
    item: str, params: Mapping[str, Any], section: Section
) -> CheckResult:
    router: Optional[Router] = section.get(item)
    if router is None:
        yield item_missing_result(section, "Router not found in flowwler inventory")
        return

    protocol = router.get("protocol", "unknown")
    # The daemon omits sampling_rate when it is 0 (unknown).
    sampling_rate = router.get("sampling_rate") or 0
    sampling = f"1:{sampling_rate}" if sampling_rate > 0 else "unknown"
    last_seen = router.get("last_seen", "unknown")

    if router.get("up", False):
        yield Result(
            state=State.OK,
            summary=f"Up ({protocol}, sampling {sampling})",
            details=f"Last seen: {last_seen}",
        )
        return

    state = State(params.get("down_state", DEFAULT_PARAMS["down_state"]))
    yield Result(state=state, summary=f"Down ({protocol})", details=f"Last seen: {last_seen}")


agent_section_flowwler_routers = AgentSection(
    name="flowwler_routers",
    parse_function=parse_flowwler_routers,
)

check_plugin_flowwler_routers = CheckPlugin(
    name="flowwler_routers",
    service_name="flowwler Router %s",
    discovery_function=discover_flowwler_routers,
    check_function=check_flowwler_routers,
    check_ruleset_name="flowwler_routers",
    check_default_parameters=DEFAULT_PARAMS,
)
