"""checkmk check plugin: flowwler daemon status.

Single service reporting version, uptime, daemon health and the outcome of the
most recent config reload. No check parameters.
Service name: "flowwler Status"
"""

import json
from typing import Any, Dict, Optional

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

from ._common import FETCH_FAILED_KEY

Section = Dict[str, Any]


def parse_flowwler_status(string_table: StringTable) -> Optional[Section]:
    if not string_table:
        return None
    try:
        data = json.loads(string_table[0][0])
    except (json.JSONDecodeError, IndexError, KeyError):
        return None
    if not isinstance(data, dict):
        return None
    return data


HEALTH_KEY = "_health"  # /health result added by the agent


def discover_flowwler_status(section: Optional[Section]) -> DiscoveryResult:
    if section is not None:
        yield Service()


def _format_uptime(seconds: float) -> str:
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, _ = divmod(seconds, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def check_flowwler_status(section: Optional[Section]) -> CheckResult:
    if section is None:
        yield Result(state=State.UNKNOWN, summary="No status data available")
        return

    health = section.get(HEALTH_KEY)
    if isinstance(health, dict) and health.get("status") == "unhealthy":
        failing = ", ".join(str(c) for c in health.get("failing") or []) or "unknown"
        yield Result(state=State.CRIT, summary=f"Unhealthy: failing components: {failing}")

    if FETCH_FAILED_KEY in section:
        yield Result(
            state=State.UNKNOWN,
            summary=f"Fetch failed: {section[FETCH_FAILED_KEY]}",
        )
        return

    version = section.get("version", "unknown")
    uptime = _format_uptime(section.get("uptime_seconds", 0))
    dry_run = section.get("dry_run", False)

    summary = f"Version: {version}, uptime: {uptime}"
    if dry_run:
        summary += " (dry-run mode)"

    last_reload = section.get("last_reload")
    if last_reload is None:
        yield Result(state=State.OK, summary=summary, details="No reload since startup")
        return

    if not isinstance(last_reload, dict):
        yield Result(state=State.UNKNOWN, summary=summary, details="last_reload data malformed")
        return

    if last_reload.get("success"):
        yield Result(
            state=State.OK,
            summary=summary,
            details=(
                f"Last reload succeeded at {last_reload.get('completed_at', 'unknown')} "
                f"(trigger: {last_reload.get('trigger', 'unknown')})"
            ),
        )
        return

    error = last_reload.get("error", "unknown error")
    yield Result(
        state=State.CRIT,
        summary=f"{summary} - last reload failed: {error}",
        details=(
            f"Trigger: {last_reload.get('trigger', 'unknown')}, "
            f"completed_at: {last_reload.get('completed_at', 'unknown')}"
        ),
    )


agent_section_flowwler_status = AgentSection(
    name="flowwler_status",
    parse_function=parse_flowwler_status,
)

check_plugin_flowwler_status = CheckPlugin(
    name="flowwler_status",
    service_name="flowwler Status",
    discovery_function=discover_flowwler_status,
    check_function=check_flowwler_status,
)
