"""checkmk check plugin: flowwler active mitigations, global summary.

Single service counting active mitigations by type and source. It also covers
mitigations (particularly manual ones) that may not appear in a group's
active_victims. Informational: always OK, no check parameters.
Service name: "flowwler Mitigations"
"""

import json
from collections import Counter
from typing import Any, Dict, List, Optional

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

from ._common import FETCH_FAILED_KEY

Section = Optional[List[Dict[str, Any]]]  # None: the agent could not fetch the endpoint


def parse_flowwler_mitigations(string_table: StringTable) -> Section:
    if not string_table:
        return []
    try:
        raw = json.loads(string_table[0][0])
    except (json.JSONDecodeError, IndexError, KeyError):
        return []
    if isinstance(raw, dict) and FETCH_FAILED_KEY in raw:
        return None
    if not isinstance(raw, list):
        return []
    return [m for m in raw if isinstance(m, dict)]


def discover_flowwler_mitigations(section: Section) -> DiscoveryResult:
    yield Service()


def check_flowwler_mitigations(section: Section) -> CheckResult:
    if section is None:
        yield Result(state=State.UNKNOWN, summary="Fetch failed: mitigations unavailable")
        return
    by_type = Counter(m.get("type", "unknown") for m in section)
    by_source = Counter(m.get("source", "unknown") for m in section)

    yield Metric("active_mitigations", len(section))

    if not section:
        yield Result(state=State.OK, summary="No active mitigations")
        return

    type_breakdown = ", ".join(f"{count} {kind}" for kind, count in sorted(by_type.items()))
    source_breakdown = ", ".join(f"{count} {src}" for src, count in sorted(by_source.items()))
    yield Result(
        state=State.OK,
        summary=f"{len(section)} active mitigation(s): {type_breakdown}",
        details=f"By source: {source_breakdown}",
    )


agent_section_flowwler_mitigations = AgentSection(
    name="flowwler_mitigations",
    parse_function=parse_flowwler_mitigations,
)

check_plugin_flowwler_mitigations = CheckPlugin(
    name="flowwler_mitigations",
    service_name="flowwler Mitigations",
    discovery_function=discover_flowwler_mitigations,
    check_function=check_flowwler_mitigations,
)
