"""Shared helpers in agent_based/_common.py."""

import json


def _common(load_check):
    load_check("flowwler_routers")  # installs the cmk stub and the package
    import importlib

    return importlib.import_module("cmk.plugins.flowwler.agent_based._common")


def test_parse_list_section_by_field_and_callable(load_check):
    c = _common(load_check)
    table = [[json.dumps([{"n": "a"}, {"n": ""}, "junk", {"n": "b"}])]]
    assert list(c.parse_list_section(table, "n")) == ["a", "b"]
    assert list(c.parse_list_section(table, lambda e: e["n"].upper())) == ["A", "B"]


def test_parse_list_section_degenerate_input(load_check):
    c = _common(load_check)
    assert c.parse_list_section([], "n") == {}
    assert c.parse_list_section([["not json"]], "n") == {}
    assert c.parse_list_section([['{"x": 1}']], "n") == {}


def test_item_missing_result(load_check):
    c = _common(load_check)
    failed = c.parse_list_section([[json.dumps({"_fetch_failed": "boom"})]], "n")
    assert "boom" in c.item_missing_result(failed, "nope").summary
    assert c.item_missing_result({}, "nope").summary == "nope"
