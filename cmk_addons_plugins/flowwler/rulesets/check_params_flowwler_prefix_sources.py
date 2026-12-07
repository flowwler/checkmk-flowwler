"""checkmk ruleset: flowwler external prefix source freshness parameters."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, Integer
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("flowwler Prefix Source"),
        help_text=Help(
            "Warn ahead of a stale external prefix source (IRR, NetBox, or URL "
            "subnet/whitelist import) that has stopped refreshing successfully."
        ),
        elements={
            "warn_hours": DictElement(
                parameter_form=Integer(
                    title=Title("Warn when last refresh is older than (hours)"),
                    prefill=DefaultValue(24),
                    unit_symbol="hours",
                ),
                required=False,
            ),
            "crit_hours": DictElement(
                parameter_form=Integer(
                    title=Title("Critical when last refresh is older than (hours)"),
                    prefill=DefaultValue(72),
                    unit_symbol="hours",
                ),
                required=False,
            ),
        },
    )


rule_spec_flowwler_prefix_sources = CheckParameters(
    name="flowwler_prefix_sources",
    title=Title("flowwler Prefix Source"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("Group / source")),
)
