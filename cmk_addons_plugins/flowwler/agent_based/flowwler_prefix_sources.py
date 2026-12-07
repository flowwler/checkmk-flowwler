"""checkmk check plugin: flowwler external prefix source freshness.

One service per group that has an external prefix source configured (IRR,
NetBox, or URL subnet/whitelist imports).
Service name: "flowwler Prefix Source <group>/<source>"
"""

import time
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional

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

PrefixSource = Dict[str, Any]
Section = Dict[str, PrefixSource]

DEFAULT_PARAMS: Dict[str, Any] = {"warn_hours": 24, "crit_hours": 72}


def _item_for(source: PrefixSource) -> str:
    """Build the discovery item key for one prefix source.

    A trailing or leading "/" marks group-only and source-only entries so they
    cannot collide with a combined "group/source" key or with each other.
    """
    group = source.get("group", "")
    kind = source.get("source", "")
    if group and kind:
        return f"{group}/{kind}"
    if group:
        return f"{group}/"
    if kind:
        return f"/{kind}"
    return ""


def parse_flowwler_prefix_sources(string_table: StringTable) -> Section:
    return parse_list_section(string_table, _item_for)


def discover_flowwler_prefix_sources(section: Section) -> DiscoveryResult:
    for item in section:
        if item == FETCH_FAILED_KEY:
            continue
        yield Service(item=item)


def parse_rfc3339(value: Any) -> Optional[float]:
    """Parse an RFC3339 UTC timestamp into epoch seconds, or None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    if parsed.year <= 1:
        # Go zero time (0001-01-01T00:00:00Z): never refreshed.
        return None
    return parsed.timestamp()


def _check_prefix_source(
    item: str, params: Mapping[str, Any], section: Section, now: float
) -> CheckResult:
    source: Optional[PrefixSource] = section.get(item)
    if source is None:
        yield item_missing_result(section, "Prefix source not found in flowwler configuration")
        return

    ipv4_routes = source.get("ipv4_routes", 0)
    ipv6_routes = source.get("ipv6_routes", 0)
    details = f"IPv4 routes: {ipv4_routes}, IPv6 routes: {ipv6_routes}"

    resolve_duration = source.get("resolve_duration_seconds")
    if resolve_duration is not None:
        yield Metric("prefix_resolve_duration_seconds", resolve_duration)

    refreshed_at = parse_rfc3339(source.get("last_refresh_at"))
    if refreshed_at is None:
        yield Result(state=State.UNKNOWN, summary="No successful refresh recorded", details=details)
        return

    age_hours = (now - refreshed_at) / 3600
    warn_hours = params.get("warn_hours", DEFAULT_PARAMS["warn_hours"])
    crit_hours = params.get("crit_hours", DEFAULT_PARAMS["crit_hours"])

    summary = (
        f"Last refreshed {round(age_hours, 1)}h ago "
        f"({ipv4_routes} IPv4 / {ipv6_routes} IPv6 routes)"
    )

    if age_hours >= crit_hours:
        yield Result(state=State.CRIT, summary=summary, details=details)
    elif age_hours >= warn_hours:
        yield Result(state=State.WARN, summary=summary, details=details)
    else:
        yield Result(state=State.OK, summary=summary, details=details)


def check_flowwler_prefix_sources(
    item: str, params: Mapping[str, Any], section: Section
) -> CheckResult:
    yield from _check_prefix_source(item, params, section, time.time())


agent_section_flowwler_prefix_sources = AgentSection(
    name="flowwler_prefix_sources",
    parse_function=parse_flowwler_prefix_sources,
)

check_plugin_flowwler_prefix_sources = CheckPlugin(
    name="flowwler_prefix_sources",
    service_name="flowwler Prefix Source %s",
    discovery_function=discover_flowwler_prefix_sources,
    check_function=check_flowwler_prefix_sources,
    check_ruleset_name="flowwler_prefix_sources",
    check_default_parameters=DEFAULT_PARAMS,
)
