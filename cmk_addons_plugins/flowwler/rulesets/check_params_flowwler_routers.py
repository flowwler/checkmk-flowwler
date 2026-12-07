"""checkmk ruleset: flowwler flow exporter (router) liveness parameters."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, ServiceState
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("flowwler Router"),
        help_text=Help("Monitoring state when a flow exporter stops sending packets."),
        elements={
            "down_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State when router is down"),
                    help_text=Help(
                        "flowwler considers a router down once no packets have been "
                        "received from it within the last 120 seconds."
                    ),
                    prefill=DefaultValue(2),
                ),
                required=False,
            ),
        },
    )


rule_spec_flowwler_routers = CheckParameters(
    name="flowwler_routers",
    title=Title("flowwler Router"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("Router address")),
)
