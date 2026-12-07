"""checkmk ruleset: flowwler group active-mitigation posture parameters."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, ServiceState
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("flowwler Group"),
        help_text=Help(
            "Monitoring state for a group's active-mitigation posture, rolled up "
            "from its active_victims. 'active' means at least one victim is "
            "currently above threshold; 'hold-down' means an attack recently "
            "cleared and the engine is watching for re-escalation."
        ),
        elements={
            "active_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State when any victim is in phase 'active'"),
                    help_text=Help(
                        "By the time a victim reaches 'active', flowwler's escalation "
                        "engine has typically already applied a mitigation "
                        "automatically, so this defaults to WARN."
                    ),
                    prefill=DefaultValue(1),
                ),
                required=False,
            ),
            "holddown_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State when victims are only in phase 'hold-down'"),
                    prefill=DefaultValue(0),
                ),
                required=False,
            ),
        },
    )


rule_spec_flowwler_groups = CheckParameters(
    name="flowwler_groups",
    title=Title("flowwler Group"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("Group name")),
)
