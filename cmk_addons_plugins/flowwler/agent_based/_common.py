"""Helpers shared by the flowwler check plugins (list-section parsing, fetch failures)."""

import json
from typing import Any, Callable, Dict, Union

from cmk.agent_based.v2 import Result, State, StringTable

FETCH_FAILED_KEY = "_fetch_failed"  # marker emitted by the agent when the endpoint fetch failed


def parse_list_section(
    string_table: StringTable, key: Union[str, Callable[[Dict[str, Any]], str]]
) -> Dict[str, Dict[str, Any]]:
    """Parse a JSON-list section into {item: entry}.

    ``key`` is the entry field holding the item name, or a callable deriving it.
    Entries without an item are dropped. A failed fetch (agent marker) becomes
    ``{FETCH_FAILED_KEY: {"error": ...}}``; unparseable input becomes ``{}``.
    """
    if not string_table:
        return {}
    try:
        raw = json.loads(string_table[0][0])
    except (json.JSONDecodeError, IndexError, KeyError):
        return {}
    if isinstance(raw, dict) and FETCH_FAILED_KEY in raw:
        return {FETCH_FAILED_KEY: {"error": str(raw[FETCH_FAILED_KEY])}}
    if not isinstance(raw, list):
        return {}

    item_of = key if callable(key) else (lambda entry: entry.get(key, ""))
    section: Dict[str, Dict[str, Any]] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        item = item_of(entry)
        if item:
            section[item] = entry
    return section


def fetch_failed_result(section: Dict[str, Any]) -> Result:
    return Result(
        state=State.UNKNOWN,
        summary=f"Fetch failed: {section[FETCH_FAILED_KEY].get('error', 'unknown error')}",
    )


def item_missing_result(section: Dict[str, Any], not_found_summary: str) -> Result:
    """Result for an item absent from the section: fetch failure if flagged, else UNKNOWN."""
    if FETCH_FAILED_KEY in section:
        return fetch_failed_result(section)
    return Result(state=State.UNKNOWN, summary=not_found_summary)
