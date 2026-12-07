"""checkmk ruleset: flowwler BGP peer session status parameters."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, ServiceState
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("flowwler BGP Peer"),
        help_text=Help("Monitoring state when a BGP peer session is not established."),
        elements={
            "not_established_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State when session is not established"),
                    help_text=Help(
                        "Any session state other than 'established' (idle, connect, "
                        "active, opensent, openconfirm)."
                    ),
                    prefill=DefaultValue(2),
                ),
                required=False,
            ),
        },
    )


rule_spec_flowwler_bgp_peers = CheckParameters(
    name="flowwler_bgp_peers",
    title=Title("flowwler BGP Peer"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("BGP neighbor address")),
)
