"""Tests for the flowwler checkmk rulesets.

cmk.rulesets.v1 is not importable off a checkmk server, so these use the
stub installed by the load_ruleset fixture. Each check-params ruleset's
DictElement keys must match the check plugin's DEFAULT_PARAMS, and its name
must match check_ruleset_name; otherwise configured thresholds are silently
ignored.
"""

import pytest

CHECK_PARAMS_RULESETS = [
    (
        "check_params_flowwler_routers",
        "rule_spec_flowwler_routers",
        "flowwler_routers",
        "check_plugin_flowwler_routers",
    ),
    (
        "check_params_flowwler_bgp_peers",
        "rule_spec_flowwler_bgp_peers",
        "flowwler_bgp_peers",
        "check_plugin_flowwler_bgp_peers",
    ),
    (
        "check_params_flowwler_notification_targets",
        "rule_spec_flowwler_notification_targets",
        "flowwler_notification_targets",
        "check_plugin_flowwler_notification_targets",
    ),
    (
        "check_params_flowwler_prefix_sources",
        "rule_spec_flowwler_prefix_sources",
        "flowwler_prefix_sources",
        "check_plugin_flowwler_prefix_sources",
    ),
    (
        "check_params_flowwler_groups",
        "rule_spec_flowwler_groups",
        "flowwler_groups",
        "check_plugin_flowwler_groups",
    ),
]


@pytest.mark.parametrize(
    "ruleset_module, rule_spec_name, check_plugin_module, check_plugin_name",
    CHECK_PARAMS_RULESETS,
)
def test_ruleset_keys_match_check_plugin_default_params(
    ruleset_module,
    rule_spec_name,
    check_plugin_module,
    check_plugin_name,
    load_ruleset,
    load_check,
):
    ruleset = load_ruleset(ruleset_module)
    check = load_check(check_plugin_module)

    rule_spec = getattr(ruleset, rule_spec_name)
    check_plugin = getattr(check, check_plugin_name)
    form = rule_spec.parameter_form()

    assert set(form.elements) == set(check.DEFAULT_PARAMS)
    assert rule_spec.name == check_plugin.check_ruleset_name


@pytest.mark.parametrize(
    "ruleset_module, rule_spec_name",
    [(m, r) for m, r, _cp, _cpn in CHECK_PARAMS_RULESETS],
)
def test_ruleset_uses_service_state_import(ruleset_module, rule_spec_name, load_ruleset):
    # Building the form proves the form_specs imports resolve.
    ruleset = load_ruleset(ruleset_module)
    rule_spec = getattr(ruleset, rule_spec_name)
    form = rule_spec.parameter_form()
    assert len(form.elements) > 0


def test_special_agent_ruleset_top_level_keys(load_ruleset):
    ruleset = load_ruleset("special_agent_flowwler")
    form = ruleset.rule_spec_flowwler.parameter_form()
    assert set(form.elements) == {"scheme", "port", "no_tls_verify", "auth"}


def test_special_agent_ruleset_auth_choices_are_none_and_api_key(load_ruleset):
    # agent_flowwler supports only an API key, no Bearer or Basic auth.
    ruleset = load_ruleset("special_agent_flowwler")
    form = ruleset.rule_spec_flowwler.parameter_form()
    auth_form = form.elements["auth"].parameter_form
    names = {element.name for element in auth_form.elements}
    assert names == {"none", "api_key"}


def test_special_agent_ruleset_defaults(load_ruleset):
    ruleset = load_ruleset("special_agent_flowwler")
    form = ruleset.rule_spec_flowwler.parameter_form()
    assert form.elements["scheme"].parameter_form.prefill.value == "http"
    assert form.elements["port"].parameter_form.prefill.value == 9731
    assert form.elements["no_tls_verify"].parameter_form.prefill.value is False
    assert form.elements["auth"].parameter_form.prefill.value == "none"


def test_special_agent_ruleset_name_matches_server_side_calls(load_ruleset, load_server_side_calls):
    ruleset = load_ruleset("special_agent_flowwler")
    ssc = load_server_side_calls("special_agent_flowwler")
    assert ruleset.rule_spec_flowwler.name == ssc.special_agent_flowwler.name
