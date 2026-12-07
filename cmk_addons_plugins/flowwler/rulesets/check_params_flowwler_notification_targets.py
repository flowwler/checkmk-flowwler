"""checkmk ruleset: flowwler notification target delivery health parameters."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, ServiceState
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("flowwler Notification Target"),
        help_text=Help(
            "Monitoring state when a notification target's most recent delivery "
            "attempt failed. A broken alert channel is silent until the next real "
            "attack, so this defaults to CRIT."
        ),
        elements={
            "delivery_failure_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State when the last delivery attempt failed"),
                    prefill=DefaultValue(2),
                ),
                required=False,
            ),
        },
    )


rule_spec_flowwler_notification_targets = CheckParameters(
    name="flowwler_notification_targets",
    title=Title("flowwler Notification Target"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("Notification target name")),
)
