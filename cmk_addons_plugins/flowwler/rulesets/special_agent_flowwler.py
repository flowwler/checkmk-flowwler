"""checkmk 2.3+ ruleset: flowwler special agent."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    CascadingSingleChoice,
    CascadingSingleChoiceElement,
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    Password,
    SingleChoice,
    SingleChoiceElement,
)
from cmk.rulesets.v1.rule_specs import SpecialAgent, Topic


def _authentication_form() -> CascadingSingleChoice:
    return CascadingSingleChoice(
        title=Title("Authentication"),
        help_text=Help(
            "flowwler has no authentication by default. When an API key is "
            "configured on the daemon, select API Key here; it is sent as "
            "the X-API-Key header."
        ),
        elements=[
            CascadingSingleChoiceElement(
                name="none",
                title=Title("None"),
                parameter_form=Dictionary(elements={}),
            ),
            CascadingSingleChoiceElement(
                name="api_key",
                title=Title("API Key"),
                parameter_form=Dictionary(
                    elements={
                        "api_key": DictElement(
                            parameter_form=Password(title=Title("API key")),
                            required=True,
                        ),
                    }
                ),
            ),
        ],
        prefill=DefaultValue("none"),
    )


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("flowwler"),
        help_text=Help(
            "Special agent for flowwler, a NetFlow/IPFIX/sFlow-driven DDoS "
            "detection and BGP FlowSpec/blackhole mitigation daemon."
        ),
        elements={
            "scheme": DictElement(
                parameter_form=SingleChoice(
                    title=Title("Scheme"),
                    elements=[
                        SingleChoiceElement(name="http", title=Title("HTTP")),
                        SingleChoiceElement(name="https", title=Title("HTTPS")),
                    ],
                    prefill=DefaultValue("http"),
                ),
                required=True,
            ),
            "port": DictElement(
                parameter_form=Integer(
                    title=Title("Port"),
                    help_text=Help("TCP port flowwler's HTTP API listens on. Default is 9731."),
                    prefill=DefaultValue(9731),
                ),
                required=False,
            ),
            "no_tls_verify": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Disable TLS certificate verification"),
                    help_text=Help(
                        "Only relevant with HTTPS. Enable only for lab/self-signed "
                        "certificate environments."
                    ),
                    prefill=DefaultValue(False),
                ),
                required=True,
            ),
            "auth": DictElement(
                parameter_form=_authentication_form(),
                required=True,
            ),
        },
    )


rule_spec_flowwler = SpecialAgent(
    name="flowwler",
    title=Title("flowwler"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
)
