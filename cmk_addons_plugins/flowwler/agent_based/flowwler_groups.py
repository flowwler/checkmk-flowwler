"""checkmk check plugin: flowwler group active-mitigation posture.

One service per configured group, summarising its active_victims from
GET /api/v1/groups: number of victims and the worst phase among them.
Service name: "flowwler Group <name>"
"""

from typing import Any, Dict, List, Mapping, Optional

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Metric,
    Result,
    Service,
    State,
    StringTable,
)

from ._common import FETCH_FAILED_KEY, item_missing_result, parse_list_section

Group = Dict[str, Any]
Section = Dict[str, Group]

DEFAULT_PARAMS: Dict[str, Any] = {
    "active_state": int(State.WARN),
    "holddown_state": int(State.OK),
}


def parse_flowwler_groups(string_table: StringTable) -> Section:
    return parse_list_section(string_table, "name")


def discover_flowwler_groups(section: Section) -> DiscoveryResult:
    for name in section:
        if name == FETCH_FAILED_KEY:
            continue
        yield Service(item=name)


def _victim_detail(victim: Dict[str, Any]) -> str:
    mitigation_types = ", ".join(victim.get("mitigation_types", []) or []) or "alert-only"
    attack_id = victim.get("attack_id", "")
    suffix = f", attack {attack_id}" if attack_id else ""
    return (
        f"{victim.get('victim_ip', 'unknown')}: {victim.get('phase', 'unknown')} "
        f"(level {victim.get('current_level', 0)}, {mitigation_types}{suffix})"
    )


def check_flowwler_groups(
    item: str, params: Mapping[str, Any], section: Section
) -> CheckResult:
    group: Optional[Group] = section.get(item)
    if group is None:
        yield item_missing_result(section, "Group not found in flowwler configuration")
        return

    raw_victims = group.get("active_victims") or []
    victims: List[Dict[str, Any]] = [v for v in raw_victims if isinstance(v, dict)]
    yield Metric("active_victims", len(victims))

    if not victims:
        yield Result(state=State.OK, summary="No active victims")
        return

    worst_phase = "active" if any(v.get("phase") == "active" for v in victims) else "hold-down"
    state_key = "active_state" if worst_phase == "active" else "holddown_state"
    state = State(params.get(state_key, DEFAULT_PARAMS[state_key]))

    yield Result(
        state=state,
        summary=f"{len(victims)} active victim(s), worst phase: {worst_phase}",
        details="\n".join(_victim_detail(v) for v in victims),
    )


agent_section_flowwler_groups = AgentSection(
    name="flowwler_groups",
    parse_function=parse_flowwler_groups,
)

check_plugin_flowwler_groups = CheckPlugin(
    name="flowwler_groups",
    service_name="flowwler Group %s",
    discovery_function=discover_flowwler_groups,
    check_function=check_flowwler_groups,
    check_ruleset_name="flowwler_groups",
    check_default_parameters=DEFAULT_PARAMS,
)
