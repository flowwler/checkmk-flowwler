"""checkmk check plugin: flowwler notification target delivery health.

One service per configured notification target (webhook/slack/teams/etc).
Service name: "flowwler Notification Target <name>"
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

Target = Dict[str, Any]
Section = Dict[str, Target]

DEFAULT_PARAMS: Dict[str, Any] = {"delivery_failure_state": int(State.CRIT)}


def parse_flowwler_notification_targets(string_table: StringTable) -> Section:
    return parse_list_section(string_table, "name")


def discover_flowwler_notification_targets(section: Section) -> DiscoveryResult:
    for name in section:
        if name == FETCH_FAILED_KEY:
            continue
        yield Service(item=name)


def _last_attempt_failed(target: Target) -> bool:
    """True when the most recent delivery attempt failed.

    The API sets last_error if and only if the last attempt did not succeed,
    so last_fired_at and last_succeeded_at need no comparison.
    """
    return bool(target.get("last_error"))


def check_flowwler_notification_targets(
    item: str, params: Mapping[str, Any], section: Section
) -> CheckResult:
    target: Optional[Target] = section.get(item)
    if target is None:
        yield item_missing_result(section, "Target not found in flowwler configuration")
        return

    target_type = target.get("type", "unknown")
    scope = target.get("scope", "unknown")
    details = f"Type: {target_type}, scope: {scope}"

    if not target.get("last_fired_at") and not target.get("last_error"):
        yield Result(state=State.OK, summary="No delivery attempts yet", details=details)
        return

    if _last_attempt_failed(target):
        state = State(
            params.get("delivery_failure_state", DEFAULT_PARAMS["delivery_failure_state"])
        )
        yield Result(
            state=state,
            summary=f"Last delivery failed: {target.get('last_error')}",
            details=details,
        )
        return

    yield Result(
        state=State.OK,
        summary=f"Last delivery succeeded at {target.get('last_succeeded_at', 'unknown')}",
        details=details,
    )


agent_section_flowwler_notification_targets = AgentSection(
    name="flowwler_notification_targets",
    parse_function=parse_flowwler_notification_targets,
)

check_plugin_flowwler_notification_targets = CheckPlugin(
    name="flowwler_notification_targets",
    service_name="flowwler Notification Target %s",
    discovery_function=discover_flowwler_notification_targets,
    check_function=check_flowwler_notification_targets,
    check_ruleset_name="flowwler_notification_targets",
    check_default_parameters=DEFAULT_PARAMS,
)
